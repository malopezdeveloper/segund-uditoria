import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from Engine.preparar import environment_ready

class BuildEnvironmentTests(unittest.TestCase):
    def test_existing_but_broken_environment_is_not_reused(self):
        with patch.object(Path,'is_file',return_value=True),patch('Engine.preparar.subprocess.run',side_effect=OSError('Base interpreter missing')):
            self.assertFalse(environment_ready(Path('python.exe')))

    def test_incompatible_environment_is_not_reused(self):
        with patch.object(Path,'is_file',return_value=True),patch('Engine.preparar.subprocess.run',return_value=SimpleNamespace(returncode=1)):
            self.assertFalse(environment_ready(Path('python.exe')))

    def test_working_environment_is_reused(self):
        with patch.object(Path,'is_file',return_value=True),patch('Engine.preparar.subprocess.run',return_value=SimpleNamespace(returncode=0)):
            self.assertTrue(environment_ready(Path('python.exe')))
