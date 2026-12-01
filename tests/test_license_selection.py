"""Reglas de evidencia: no ocultar una clave por una coincidencia ambigua."""
import unittest
from auditoria.model import key_rows, license_rows, installed_partial
from auditoria.generic_keys import generic_kind, INSTALLATION_KEYS, KMS_KEYS

REG = 'ABCDE-12345-FGHIJ-67890-KLMNO'
OEM = 'PQRST-12345-UVWXY-67890-ZABCD'
COLLISION = 'PQRST-12345-UVWXY-67890-KLMNO'
GENERIC = 'VK7JG-NPHTM-C97JM-9MPGT-3V66T'
KMS = 'W269N-WFGWX-YVC9B-4J6C9-T83GX'


class SelectionTests(unittest.TestCase):
    def test_oem_match_hides_other_registry_key(self):
        rows = key_rows(REG, OEM, partial='zabcd')
        text = ' '.join(r.text for r in rows)
        self.assertIn(OEM, text)
        self.assertNotIn(REG, text)
        self.assertNotIn('CLAVE REGISTRO', text)
        self.assertNotIn('CLAVE INSTALADA', text)

    def test_registry_match_keeps_both(self):
        rows = key_rows(REG, OEM, partial='KLMNO')
        self.assertIn(REG, [r.value for r in rows])
        self.assertIn(OEM, [r.value for r in rows])
        self.assertIn('Coincide (5): REGISTRO', rows[0].value)

    def test_same_full_keys_deduplicated(self):
        rows = key_rows(REG, REG, partial='KLMNO')
        self.assertEqual(sum(r.value == REG for r in rows), 1)
        self.assertEqual(rows[-1].label, 'CLAVE REGISTRO = OEM')
        self.assertFalse(any(r.label == 'CLAVE INSTALADA' for r in rows))

    def test_same_last_five_different_full_keys_keep_both(self):
        rows = key_rows(REG, COLLISION, partial='KLMNO')
        self.assertIn('AMBIGUA', rows[0].value)
        self.assertIn(REG, [r.value for r in rows])
        self.assertIn(COLLISION, [r.value for r in rows])

    def test_unmatched_partial_keeps_available_keys(self):
        rows = key_rows(REG, OEM, partial='ZZZZZ')
        self.assertIn('Sin coincidencia', rows[0].value)
        self.assertIn(REG, [r.value for r in rows])
        self.assertIn(OEM, [r.value for r in rows])

    def test_no_partial_keeps_both(self):
        self.assertIn(REG, [r.value for r in key_rows(REG, OEM)])
        self.assertIn(OEM, [r.value for r in key_rows(REG, OEM)])

    def test_generic_registry_hides_full_key_and_suffix(self):
        for generic in (GENERIC, KMS):
            rows = key_rows(generic, OEM, partial=generic[-5:])
            text = ' '.join(r.text for r in rows)
            self.assertNotIn(generic, text)
            self.assertNotIn(generic[-5:], text)
            self.assertIn('GENÉRICA', text)
            self.assertIn(OEM, text)

    def test_generic_registry_not_in_installed_record_still_hidden(self):
        text = ' '.join(r.text for r in key_rows(GENERIC, OEM, partial='ZZZZZ'))
        self.assertNotIn(GENERIC, text)
        self.assertIn('GENÉRICA', text)

    def test_unknown_full_key_with_generic_suffix_not_called_generic(self):
        unknown = 'ABCDE-12345-FGHIJ-67890-3V66T'
        self.assertIsNone(generic_kind(unknown))
        text = ' '.join(r.text for r in key_rows(unknown, OEM, partial='3V66T'))
        self.assertNotIn('GENÉRICA', text)
        self.assertIn(unknown, text)

    def test_inactive_record_cannot_select_key_over_active(self):
        products = [{'LicenseStatus': 0, 'PartialProductKey': 'KLMNO'},
                    {'LicenseStatus': 1, 'PartialProductKey': 'ZABCD'}]
        partial, ambiguous = installed_partial(products)
        self.assertEqual(partial, 'ZABCD')
        self.assertFalse(ambiguous)
        text = ' '.join(r.text for r in license_rows('Windows 11 Pro', products, REG, OEM))
        self.assertNotIn(REG, text)
        self.assertIn(OEM, text)

    def test_multiple_active_partials_do_not_hide_either(self):
        products = [{'LicenseStatus': 1, 'PartialProductKey': 'KLMNO'},
                    {'LicenseStatus': 1, 'PartialProductKey': 'ZABCD'}]
        self.assertEqual(installed_partial(products), (None, True))
        text = ' '.join(r.text for r in license_rows('Windows 11 Pro', products, REG, OEM))
        self.assertIn(REG, text)
        self.assertIn(OEM, text)
        self.assertIn('ambigua', text)

    def test_non_active_single_record_match_does_not_claim_activated(self):
        rows = license_rows('Windows 11 Pro', [{'LicenseStatus': 5,
                            'PartialProductKey': 'ZABCD'}], REG, OEM)
        self.assertIn('SIN ACTIVAR', rows[0].value)
        self.assertNotIn(REG, ' '.join(r.text for r in rows))
        self.assertFalse(any('ACTIVADO' in r.value for r in rows))

    def test_invalid_partial_never_matches(self):
        rows = key_rows(REG, OEM, partial='CD')
        self.assertIn(REG, [r.value for r in rows])
        self.assertIn(OEM, [r.value for r in rows])

    def test_catalogue_contains_only_complete_distinct_keys(self):
        from auditoria.model import normalize_key
        self.assertTrue(INSTALLATION_KEYS.isdisjoint(KMS_KEYS))
        for key in INSTALLATION_KEYS | KMS_KEYS:
            self.assertEqual(normalize_key(key), key)

    def test_explicit_ambiguity_cannot_be_overridden_by_partial(self):
        rows = key_rows(REG, OEM, partial='ZABCD', ambiguous=True)
        self.assertIn(REG, [r.value for r in rows])
        self.assertIn(OEM, [r.value for r in rows])

    def test_unactivated_generic_desktop_matches_photo_summary(self):
        rows = license_rows('Microsoft Windows 11 Pro', [{'LicenseStatus': 5,
            'PartialProductKey': '3V66T', 'Description': 'Windows(R) Operating System, RETAIL channel'}],
            GENERIC, None)
        self.assertEqual([r.text for r in rows], [
            'WINDOWS: 11 Pro | SIN ACTIVAR',
            'CLAVE INSTALADA: GENÉRICA DE INSTALACIÓN',
            'CLAVE OEM: NO DISPONIBLE'])
        self.assertEqual(rows[0].tone, 'warning')

    def test_activated_generic_remains_activated(self):
        rows = license_rows('Windows 11 Pro', [{'LicenseStatus': 1,
            'PartialProductKey': '3V66T', 'Description': 'OS, RETAIL channel'}], GENERIC, OEM)
        self.assertEqual(rows[0].value, '11 Pro | ACTIVADO')
        self.assertEqual(rows[0].tone, 'good')
        self.assertIn(OEM, [r.value for r in rows])

    def test_old_generic_registry_does_not_hide_installed_channel(self):
        rows = license_rows('Windows 11 Pro', [{'LicenseStatus': 1,
            'PartialProductKey': 'ZZZZZ', 'Description': 'OS, RETAIL channel'}], GENERIC, OEM)
        self.assertIn('RETAIL', rows[0].value)
        self.assertNotIn('CLAVE INSTALADA: GENÉRICA DE INSTALACIÓN', [r.text for r in rows])

    def test_generic_collision_keeps_ambiguity_visible(self):
        colliding_oem = 'ABCDE-12345-FGHIJ-67890-3V66T'
        rows = license_rows('Windows 11 Pro', [{'LicenseStatus': 1,
            'PartialProductKey': '3V66T', 'Description': 'OS, RETAIL channel'}], GENERIC, colliding_oem)
        text = ' '.join(r.text for r in rows)
        self.assertIn('AMBIGUA', text)
        self.assertIn(colliding_oem, text)

    def test_oem_match_preserves_oem_description_without_installed_heading(self):
        rows = license_rows('Windows 11 Pro', [{'LicenseStatus': 1,
            'PartialProductKey': 'ZABCD', 'Description': 'OS, OEM_DM channel'}],
            REG, OEM, '[4.0] Professional OEM:DM')
        self.assertEqual([r.label for r in rows], ['WINDOWS', 'CLAVE OEM', 'OEM'])
        self.assertEqual(rows[1].value, OEM)
        self.assertEqual(rows[2].value, '[4.0] Professional OEM:DM')

    def test_equal_keys_with_unmatched_installed_suffix_keep_installed_heading(self):
        rows = key_rows(REG, REG, partial='ZZZZZ')
        self.assertTrue(any(r.label == 'CLAVE INSTALADA' for r in rows))
        self.assertIn('Sin coincidencia', rows[0].value)
