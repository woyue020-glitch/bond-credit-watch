import unittest, datetime as dt, tempfile, json
from pathlib import Path
import refresh as r

def sample(cusip, name, trade='2026-12-04', expiry='2052-11-09', rating='S&amp;P BBB-', spread='123', section='trace'):
    fields=[f'<td data-v="{name}"><span class="bond-name">{name}</span></td>','<td></td>','<td></td>','<td data-v="6"></td>',
            f'<td data-v="{spread}"></td>','<td></td>','<td></td>','<td></td>',f'<td data-v="{trade}"></td>','<td></td>',
            f'<td data-v="{expiry}"></td>', f'<td data-v="{rating}"></td>',f'<td>{cusip}</td>','<td></td>']
    return '<tr>'+''.join(fields if section=='trace' else fields[:5]+fields[7:])+'</tr>'

def page(a,b):
    return ''.join('<h2 id='+section+'></h2><table><tr>'+''.join('<th>'+x+'</th>' for x in head)+'</tr>'+rows+'</table>'
                   for section,head,rows in [('trace',r.SCHEMA,a),('benchmark',r.SCHEMA[:5]+r.SCHEMA[7:],b)]).encode()
class FeedTests(unittest.TestCase):
    def test_two_tables_merge_and_filter(self):
        same=sample('000000001','NEW ISSUER')
        more=sample('000000002','OLD ISSUER','2026-11-20',section='benchmark')
        text=page(same,sample('000000001','NEW ISSUER',section='benchmark')+more)
        data=r.parse(text,dt.datetime(2026,12,5,tzinfo=dt.timezone.utc),{})
        self.assertEqual(len(data['rows']),2)
        first,second=data['rows']
        self.assertEqual(first['issuer'],'NEW ISSUER')
        self.assertEqual(first['tenor'],'20–30 年')
        self.assertEqual(first['grade'],'BBB')
        self.assertEqual(first['reason'],'')
        self.assertEqual(first['sections'],['trace','benchmark'])
        self.assertEqual(second['reason'],'最新成交超过 7 天')
    def test_future_or_bad_schema_rejected(self):
        now=dt.datetime(2026,12,5,tzinfo=dt.timezone.utc)
        with self.assertRaises(ValueError):r.parse(b'<html>maintenance</html>',now,{})
        with self.assertRaises(ValueError):r.parse(page(sample('000000001','FUTURE','2027-12-04'),sample('000000002','FUTURE','2027-12-04',section='benchmark')),now,{})
    def test_render_two_days(self):
        # Fixed reference date matching the fixture trade dates, so the
        # 14-day freshness check in parse() never ages this test out.
        now=dt.datetime(2026,12,5,tzinfo=dt.timezone.utc)
        old=r.OUT
        try:
            with tempfile.TemporaryDirectory() as directory:
                r.OUT=Path(directory)/'out';p=Path(directory)/'feed'
                p.write_bytes(page(sample('000000001','ONE','2026-12-03'),sample('000000002','TWO','2026-12-03',section='benchmark')))
                r.run(p,now=now)
                p.write_bytes(page(sample('000000001','ONE',spread='145'),sample('000000003','THREE',section='benchmark')))
                r.run(p,now=now)
                target=r.OUT/r.OUTNAME
                data=json.loads(target.read_text().split('id="data">')[1].split('</script>')[0])
                self.assertEqual(data['counts']['new'],1)
                self.assertEqual(data['rows'][0]['change'],22)
                self.assertIsNone(data['rows'][1]['change'])
                before=target.read_bytes();p.write_bytes(b'invalid')
                with self.assertRaises(ValueError): r.run(p,now=now)
                self.assertEqual(target.read_bytes(),before)
        finally:r.OUT=old
if __name__=='__main__':unittest.main()
