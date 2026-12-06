import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from Engine.signing import sign_executable


class SigningTests(unittest.TestCase):
    def test_signing_command_handles_spaces_and_returns_verified_metadata(self):
        with TemporaryDirectory() as folder:
            engine=Path(folder)/'Engine con espacios';engine.mkdir()
            exe=engine/'Aplicacion de prueba.exe';exe.write_bytes(b'fake PE for orchestration test')
            info={'type':'self-signed','verification':'NotTrusted',
                  'sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'thumbprint':'A'*40}
            commands=[]
            def run(command,**kwargs):
                commands.append(command)
                report=Path(command[command.index('-ReportPath')+1])
                report.write_text(json.dumps(info),encoding='utf-8-sig')
                return SimpleNamespace(returncode=0,stderr='',stdout='signed')
            result=sign_executable(exe,engine,runner=run)
            self.assertEqual(result,info)
            self.assertIn(str(exe),commands[0])
            self.assertIn(str(engine/'signing'),commands[0])
            self.assertIn('-NonInteractive',commands[0])

    def test_failure_removes_stale_report_and_does_not_claim_success(self):
        with TemporaryDirectory() as folder:
            exe=Path(folder)/'app.exe';exe.write_bytes(b'PE')
            report=exe.parent/'signature-info.json';report.write_text('{}')
            def run(*args,**kwargs):return SimpleNamespace(returncode=1,stderr='Certificate missing',stdout='')
            with self.assertRaisesRegex(RuntimeError,'Certificate missing'):
                sign_executable(exe,exe.parent,runner=run)
            self.assertFalse(report.exists())

    def test_modified_exe_or_failed_signature_is_rejected(self):
        for status,digest in [('HashMismatch','wrong'),('NotTrusted','wrong')]:
            with TemporaryDirectory() as folder:
                exe=Path(folder)/'app.exe';exe.write_bytes(b'PE')
                def run(command,**kwargs):
                    (exe.parent/'signature-info.json').write_text(json.dumps(
                        {'type':'self-signed','verification':status,'sha256':digest}))
                    return SimpleNamespace(returncode=0,stderr='',stdout='')
                with self.assertRaises(RuntimeError):sign_executable(exe,exe.parent,runner=run)

    def test_missing_verification_report_is_rejected(self):
        with TemporaryDirectory() as folder:
            exe=Path(folder)/'app.exe';exe.write_bytes(b'PE')
            def run(*args,**kwargs):return SimpleNamespace(returncode=0,stderr='',stdout='')
            with self.assertRaisesRegex(RuntimeError,'informe'):
                sign_executable(exe,exe.parent,runner=run)

    def test_unknown_error_untrusted_root_is_accepted_only_with_full_evidence(self):
        base={'type':'self-signed','verification':'UnknownError','native_verification':'0x800B0109',
              'identity_verified':True,'self_signed':True,'only_untrusted_root':True,
              'chain_status':['UntrustedRoot'],'acceptance':'local-self-signed-policy'}
        cases=[(base,True),({**base,'native_verification':'0x80096010'},False),
               ({**base,'identity_verified':False},False),({**base,'self_signed':False},False),
               ({**base,'only_untrusted_root':False},False),
               ({**base,'chain_status':['UntrustedRoot','NotTimeValid']},False),
               ({**base,'verification':'HashMismatch'},False),
               ({**base,'native_verification':'0x800B0004'},False),
               ({**base,'verification':'Valid','native_verification':'0x80096010'},False),
               ({'type':'self-signed','verification':'UnknownError'},False)]
        for info,accepted in cases:
            with self.subTest(info=info),TemporaryDirectory() as folder:
                exe=Path(folder)/'probe.exe';exe.write_bytes(b'PE report orchestration fixture')
                evidence={**info,'sha256':hashlib.sha256(exe.read_bytes()).hexdigest()}
                def run(command,**kwargs):
                    (exe.parent/'signature-info.json').write_text(json.dumps(evidence))
                    return SimpleNamespace(returncode=0,stderr='',stdout='')
                if accepted:self.assertEqual(sign_executable(exe,exe.parent,runner=run),evidence)
                else:
                    with self.assertRaises(RuntimeError):sign_executable(exe,exe.parent,runner=run)
