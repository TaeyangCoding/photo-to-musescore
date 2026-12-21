import tempfile
import unittest
from pathlib import Path
from fractions import Fraction

from scripts.render_variants import harmony_onsets, verify_harmony_timing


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
