"""Offline regression tests. No GITHUB_TOKEN, secret or network required."""
from copy import deepcopy
from pathlib import Path
import os
import sys
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'ci'))
import guard


class Protection(unittest.TestCase):
    def setUp(self):
        self.local = {
            'AMBIENT_API': 'false', 'GITHUB_REPOSITORY': 'TheNelfy/Lunelle-iOS',
            'GITHUB_REF': 'refs/heads/features/lunelle-codex', 'GITHUB_SHA': 'b' * 40
        }
        self.endpoints = {
            '': {'visibility': 'public'},
            '/git/ref/heads/features/lunelle-codex': {'object': {'sha': 'b' * 40}},
            '/environments/lunelle-codex': {
                'name': 'lunelle-codex', 'deployment_branch_policy': {
                    'custom_branch_policies': True, 'protected_branches': False
                }
            },
            '/environments/lunelle-codex/deployment-branch-policies': {
                'total_count': 1,
                'branch_policies': [{'name': 'features/lunelle-codex', 'type': 'branch'}]
            },
        }

    def run_guard(self):
        with patch.dict(os.environ, self.local, clear=True), patch.object(guard, 'get', self.endpoints.__getitem__):
            guard.verify()

    def test_owner_branch_only(self):
        self.run_guard()

    def test_local_context(self):
        for key, value in [
            ('AMBIENT_API', 'true'), ('AMBIENT_API', ''), ('GITHUB_REPOSITORY', 'another/fork'),
            ('GITHUB_SHA', 'a'*40), ('GITHUB_REF', 'refs/heads/main'),
            ('GITHUB_REF', 'refs/tags/features/lunelle-codex'),
        ]:
            with self.subTest(key=key, value=value), patch.dict(self.local, {key: value}), self.assertRaises(SystemExit):
                self.run_guard()

    def test_remote_context(self):
        env = '/environments/lunelle-codex'
        policies = env+'/deployment-branch-policies'
        valid = deepcopy(self.endpoints)
        for endpoint, change in [
            ('', {'visibility': 'private'}),
            (env, {'name': 'lunelle-release'}), (env, {'deployment_branch_policy': None}),
            (env, {'deployment_branch_policy': {'protected_branches': True, 'custom_branch_policies': True}}),
            (policies, {'total_count': 2}), (policies, {'branch_policies': []}),
            (policies, {'branch_policies': [{'name': 'features/*', 'type': 'branch'}]}),
            (policies, {'branch_policies': [{'name': 'features/lunelle-codex', 'type': 'tag'}]}),
            (policies, {'branch_policies': [{'name': 'release/lunelle-ios', 'type': 'branch'}]}),
        ]:
            with self.subTest(change=change), self.assertRaises(SystemExit):
                self.endpoints = deepcopy(valid)
                self.endpoints[endpoint].update(change)
                self.run_guard()


if __name__ == '__main__':
    unittest.main()
