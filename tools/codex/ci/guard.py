"""Public GitHub metadata only. Never implicitly create a deployment environment."""
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

repository = 'TheNelfy/Lunelle-iOS'
branch = 'features/lunelle-codex'
name = 'lunelle-codex'


def check(rule, message):
    if not rule:
        raise SystemExit(message)


def get(path):
    req = Request('https://api.github.com/repos/' + repository + path, headers={'Accept': 'application/vnd.github+json',
        'User-Agent': 'Lunelle-Codex-Policy', 'Authorization': 'Bearer ' + os.environ['GH_TOKEN']})
    try:
        with urlopen(req, timeout=20) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 404 and path == '/environments/' + name:
            raise SystemExit('Create the dedicated lunelle-codex environment and its exact deployment branch policy first.') from None
        raise SystemExit(f'GitHub could not verify {path} (HTTP {error.code}).') from None


def validate(environment, policies):
    policy = environment.get('deployment_branch_policy') or {}
    check(environment.get('name') == name and policy.get('custom_branch_policies') is True and
          policy.get('protected_branches') is False, 'Require selected deployment branches.')
    selected = [(rule.get('type'), rule.get('name')) for rule in policies.get('branch_policies', [])]
    check(policies.get('total_count') == 1 and selected == [('branch', branch)], 'Allow only features/lunelle-codex.')


def verify():
    check(os.environ.get('AMBIENT_API') == 'false', 'API parameters must exist only in the deployment environment.')
    check(os.environ['GITHUB_REPOSITORY'] == repository and os.environ['GITHUB_REF'] == 'refs/heads/' + branch,
          'Incorrect repository or ref')
    check(get('')['visibility'] == 'public', 'Free public standard runners only')
    check(get('/git/ref/heads/' + branch)['object']['sha'] == os.environ['GITHUB_SHA'], 'Build the current branch head only')
    prefix = '/environments/' + name
    validate(get(prefix), get(prefix + '/deployment-branch-policies'))


if __name__ == '__main__':
    verify()
    print('Verified the dedicated Codex environment, branch policy and HEAD.')
