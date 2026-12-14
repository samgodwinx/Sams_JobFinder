import unittest
from unittest.mock import patch
import priority_finder as p

class SearchTests(unittest.TestCase):
    def request(self,path):
        statuses=[]
        response=p.app.test_client().get(path); statuses.append(response.status); body=response.data
        return statuses[0],body

    def test_frontend(self):
        self.assertIn('Sam’s Job Finder',self.request('/')[1].decode())
        self.assertIn(b'const boards=',self.request('/client.js')[1])

    @patch('priority_finder.fetch')
    def test_results(self,fetch):
        p.cache.clear()
        fetch.return_value=[dict(title='Nurse',location=dict(name=loc),content='Visa sponsorship available',absolute_url='https://example.org/job') for loc in ['London','Paris']]
        status,data=self.request('/jobs/monzo')
        rows=p.json.loads(data)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['field'],'Medical & healthcare')
        self.assertEqual(rows[0]['label'],'Green')
        self.assertEqual(p.classify('No sponsorship')[0],'Red')
        self.assertEqual(p.classify('Apply today')[0],'Yellow')

    @patch('priority_finder.fetch',return_value=None)
    def test_failure(self,fetch):
        p.cache.clear()
        self.assertTrue(self.request('/jobs/monzo')[0].startswith('502'))
        self.assertTrue(self.request('/jobs/unknown')[0].startswith('404'))
