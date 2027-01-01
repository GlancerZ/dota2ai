"""Dependency-free tests for the measurement path. No Steam files or jobs required."""
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault('DRL_BASE', '/tmp/unused')
os.environ.setdefault('DRL_GAME', '/tmp/unused/game')
from worker import CLOCK_RECORD, signout
from report import summarize
from efficiency import metrics


class TestConfig(unittest.TestCase):
    def test_job_cost(self):
        worker = dict(ok=True, cores=2, startup_s=10, game_s=240, sample_s=60)
        step = dict(ok=True, slots=2, cores_per_game=2, workers=[worker, worker])
        wave = dict(mode='run', job='123', steps={'2':step})
        result = metrics([wave, wave], '123', 4, 200)
        self.assertEqual(result['gameplay_s_per_core_s'], 2)
        self.assertEqual(result['end_to_end_game_s_per_core_s'], 1.2)
        self.assertEqual(result['measured_play_share_pct'], 60)
        self.assertIsNone(result['play_disk_read_mib'])
        with self.assertRaises(ValueError):
            metrics([wave], '123', 2, 200)
        with self.assertRaises(ValueError):
            metrics([dict(wave, mode='pilot')], '123', 4, 200)

    def test_clock(self):
        for team in (2,3):
            line = f'BOTCLOCK {team} 5 158.100 7'.encode()
            self.assertEqual(CLOCK_RECORD.search(line).groups(), (str(team).encode(),b'5',b'158.100',b'7'))
        self.assertIsNone(CLOCK_RECORD.search(b'BOTCLOCK malformed'))

    def test_signout(self):
        with tempfile.TemporaryDirectory() as folder:
            test = Path(folder)/'console.log'
            test.write_text('Match signout:  duration = 1080 (1080.5) Winning team = 1\n')
            obj = {}
            self.assertTrue(signout(test, obj))
            self.assertEqual(obj['match_duration_s'],1080)
            self.assertEqual(obj['winning_team_raw'],1)

    def test_cpu_and_memory(self):
        rows = [dict(ok=True,affinity=[2*i,2*i+1],ports=[100+i*10],
                     engine_peak_pss_mib=1800,monitor_peak_pss_mib=20,engine_peak_rss_mib=2500,
                     realtime_x=4,engine_cpu_s=10,elapsed_s=20,sample_s=10,game_s=40) for i in range(2)]
        report = summarize(rows, 2, 2, 'pilot')
        self.assertTrue(report['ok'])
        self.assertTrue(report['fits_with_margin'])
        self.assertEqual(report['game_seconds_per_core_second'], 2)
        self.assertEqual(report['allocated_mib'], 16000)
        self.assertEqual(report['theoretical_slots_at_sampled_memory'],96)
        rows[1]['affinity']=[1,2]
        self.assertFalse(summarize(rows,2,2,'pilot')['ok'])
        self.assertFalse(summarize(rows[:1],2,2,'pilot')['ok'])


if __name__=='__main__':
    unittest.main()
