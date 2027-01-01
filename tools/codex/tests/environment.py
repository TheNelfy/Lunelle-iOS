"""Exercise the setup helper entirely offline. Never write a GitHub secret."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'ci'))
import setup_environment as setup


class Setup(unittest.TestCase):
    def setUp(self):
        self.writes = []
        self.envs = [{'name': 'lunelle-release'}]
        self.policies = []
        self.keys = []
        self.repo = {'visibility': 'public', 'full_name': 'TheNelfy/Lunelle-iOS', 'permissions': {'admin': True}}

    def fake(self, *args, body=None):
        if args[0] == 'secret':
            self.assertEqual(args[1:], ('list', '--repo', setup.repository, '--env', 'lunelle-codex', '--json', 'name'))
            return [{'name': k} for k in self.keys]
        path = args[-1]
        if body is not None:
            self.writes.append((args[2], path))
            if path == setup.ENVIRONMENT:
                self.envs.append({'name': 'lunelle-codex', **body})
            elif path == setup.POLICIES:
                self.policies.append(body)
            else:
                self.fail('Unexpected environment write')
            return {}
        if path == setup.BASE: return self.repo
        if path == setup.BASE + '/git/ref/heads/features/lunelle-codex':
            return {'ref': 'refs/heads/features/lunelle-codex'}
        if path == setup.BASE + '/environments?per_page=100':
            return {'environments': self.envs, 'total_count': len(self.envs)}
        if path == setup.ENVIRONMENT: return self.envs[-1]
        if path == setup.POLICIES: return {'branch_policies': self.policies, 'total_count': len(self.policies)}
        self.fail('Unexpected GitHub endpoint')

    def test_setup_and_retry(self):
        self.keys.append(setup.KEYS[0])

        def set_secret(command, check=True):
            self.assertEqual(command, ['gh', 'secret', 'set', 'LUNELLE_CODEX_API_HASH', '--repo',
                                       'TheNelfy/Lunelle-iOS', '--env', 'lunelle-codex'])
            self.keys.append(command[3])

        with patch.object(setup, 'github', self.fake), patch('builtins.print'), patch.object(setup.subprocess, 'run', side_effect=set_secret) as cli:
            for _ in range(2):
                setup.prepare()
                setup.fill_missing()
            self.assertEqual(cli.call_count, 1)
        self.assertEqual(self.writes, [('PUT', setup.ENVIRONMENT), ('POST', setup.POLICIES)])
        self.assertEqual(self.envs[0], {'name': 'lunelle-release'})
        self.assertEqual(self.policies, [{'type': 'branch', 'name': 'features/lunelle-codex'}])

    def test_no_access_or_admin(self):
        self.repo['permissions']['admin'] = False
        with patch.object(setup, 'github', self.fake), self.assertRaises(SystemExit):
            setup.prepare()
        self.assertFalse(self.writes)

    def test_refuse_open_environment(self):
        self.envs.append({'name': 'lunelle-codex', 'deployment_branch_policy': None})
        with patch.object(setup, 'github', self.fake), self.assertRaises(SystemExit):
            setup.prepare()
        self.assertFalse(self.writes)

    def test_policy_changed(self):
        with patch.object(setup, 'github', self.fake), patch.object(setup.subprocess, 'run') as cli:
            setup.prepare()
            self.policies.append({'type': 'branch', 'name': '*'})
            with self.assertRaises(SystemExit): setup.fill_missing()
            cli.assert_not_called()


if __name__ == '__main__':
    unittest.main()
