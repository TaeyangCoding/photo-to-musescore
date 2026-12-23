import tempfile
import unittest
from pathlib import Path
from fractions import Fraction
from subprocess import CompletedProcess
from unittest.mock import patch

from scripts.render_variants import harmony_onsets, validate_export_pages, verify_harmony_timing


def score(first, second=''):
    return f'<score-partwise><part id="P1"><measure>{first}</measure>{second}</part></score-partwise>'


class HarmonyTimingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a = Path(temp.name) / 'a.musicxml'
        self.b = Path(temp.name) / 'b.musicxml'

    def test_correct_transposition_and_different_divisions(self):
        self.a.write_text(score('<attributes><divisions>4</divisions></attributes><note><duration>4</duration></note><harmony><root><root-step>C</root-step></root><offset>2</offset></harmony>'))
        self.b.write_text(score('<attributes><divisions>8</divisions></attributes><forward><duration>12</duration></forward><harmony><root><root-step>D</root-step></root></harmony>'))
        verify_harmony_timing(self.a, self.b, 1)

    def test_moved_chord_fails(self):
        head = '<attributes><divisions>4</divisions></attributes>'
        q = '<note><duration>4</duration></note>'
        self.a.write_text(score(head + '<harmony/>' + q * 4))
        self.b.write_text(score(head + q * 2 + '<harmony/>' + q * 2))
        self.assertEqual(harmony_onsets(self.a)[0][-1], Fraction(0))
        self.assertEqual(harmony_onsets(self.b)[0][-1], Fraction(2))
        with self.assertRaisesRegex(ValueError, 'Chord onset changed'):
            verify_harmony_timing(self.a, self.b, 1)

    def test_backup_grace_chord_note_and_negative_offset(self):
        self.a.write_text(score('<attributes><divisions>12</divisions></attributes><note><grace/></note><note><duration>12</duration></note><note><chord/><duration>12</duration></note><backup><duration>12</duration></backup><forward><duration>9</duration></forward><harmony><offset>-3</offset><staff>2</staff></harmony>','<measure><harmony/></measure>'))
        self.assertEqual(harmony_onsets(self.a), [(0,0,2,Fraction(1,2)),(0,1,1,Fraction(0))])

    def test_missing_exported_harmony_fails(self):
        self.a.write_text(score('<harmony/>'))
        self.b.write_text(score(''))
        with self.assertRaisesRegex(ValueError, 'count differs'):
            verify_harmony_timing(self.a, self.b, 1)


class ExportPageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.stage = Path(temp.name)

    def validate(self, count, *names):
        for name in names:
            (self.stage / name).touch()
        pdf_result = CompletedProcess([], 0, f'Pages:    {count}\n', '')
        with patch('scripts.render_variants.subprocess.run', return_value=pdf_result):
            return [file.name for file in validate_export_pages(self.stage, 'A', 'pdfinfo')]

    def test_two_pages_with_identical_bytes_are_valid_in_page_order(self):
        self.assertEqual(self.validate(2, 'page-02.png', 'page-01.png'),
                         ['page-01.png', 'page-02.png'])

    def test_single_page_without_number(self):
        self.assertEqual(self.validate(1, 'page.png'), ['page.png'])

    def test_missing_page_reports_counts(self):
        with self.assertRaisesRegex(ValueError, 'PDF pages 2, PNG pages 1'):
            self.validate(2, 'page-1.png')

    def test_duplicate_number_with_same_counts_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'PDF pages 2, PNG pages 2'):
            self.validate(2, 'page-01.png', 'page-1.png')

    def test_nonconsecutive_pages_with_same_counts_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'PDF pages 2, PNG pages 2'):
            self.validate(2, 'page-1.png', 'page-3.png')

    def test_unnumbered_file_cannot_replace_a_numbered_page(self):
        with self.assertRaisesRegex(ValueError, 'PDF pages 2, PNG pages 2'):
            self.validate(2, 'page.png', 'page-2.png')

    def test_unreadable_pdf_reports_png_count(self):
        (self.stage / 'page-1.png').touch()
        result = CompletedProcess([], 1, '', 'Could not read PDF')
        with patch('scripts.render_variants.subprocess.run', return_value=result):
            with self.assertRaisesRegex(ValueError, 'PDF pages unknown, PNG pages 1'):
                validate_export_pages(self.stage, 'G', 'pdfinfo')
