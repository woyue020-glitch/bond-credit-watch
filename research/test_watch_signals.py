import unittest
from watch_signals import signals
def row(issuer,value):
    return dict(issuer=issuer,grade='BBB',tenor='5–10 年',spread=value,change=value,reason='')
class SignalTests(unittest.TestCase):
    def test_finds_unknown_name_and_weights_each_issuer_once(self):
        rows=[row('NEW NAME',140),row('A',80),row('B',81),row('C',82),row('D',83)]
        rows += [row('A',80)]*10
        result=signals(rows,'spread',25)['entries']
        self.assertEqual([r['issuer'] for r in result],['NEW NAME'])
        self.assertEqual(result[0]['peers'],4)
        self.assertEqual(result[0]['peer_median'],81.5)
    def test_small_group_or_negative_change_is_not_signal(self):
        self.assertEqual(signals([row(str(i),i) for i in range(4)],'spread',1)['comparable'],0)
        self.assertEqual(signals([row(str(i),-i*30) for i in range(5)],'change',1)['entries'],[])
