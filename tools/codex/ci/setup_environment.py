"""Owner-only, interactive GitHub CLI setup. Never run in CI. Never read secret values in Python."""
import json
import os
import subprocess
import sys

from guard import branch, check, name, repository, validate

BASE = f'repos/{repository}'
ENVIRONMENT = f'{BASE}/environments/{name}'
POLICIES = ENVIRONMENT + '/deployment-branch-policies'
KEYS = ('LUNELLE_CODEX_API_ID', 'LUNELLE_CODEX_API_HASH')


def github(*args, body=None):
    command = ['gh', *args]
    if body is not None:
        command += ['--input', '-']
    response = subprocess.run(command, input=json.dumps(body) if body is not None else None,
                              stdout=subprocess.PIPE, text=True, check=True)
    return json.loads(response.stdout)


def require_safe():
    validate(github('api', ENVIRONMENT), github('api', POLICIES))


def prepare():
    repo = github('api', BASE)
    check(repo['visibility'] == 'public' and repo['full_name'] == repository and repo['permissions']['admin'],
          'Use an administrator account for the public Lunelle-iOS repository.')
    ref = github('api', BASE + '/git/ref/heads/' + branch)
    check(ref['ref'] == 'refs/heads/' + branch, 'Codex branch unavailable.')
    current = github('api', BASE + '/environments?per_page=100')
    environments = current['environments']
    check(current['total_count'] == len(environments), 'Review environment pagination manually.')
    matches = [item for item in environments if item['name'].lower() == name]
    # No overwrites of existing settings, reviewers, other policies or secrets.
    if not matches:
        github('api', '--method', 'PUT', ENVIRONMENT, body={
            'deployment_branch_policy': {'protected_branches': False, 'custom_branch_policies': True}
        })
        policies = github('api', POLICIES)
        check(policies['total_count'] == 0, 'Unexpected existing branch policy. Review the settings.')
        github('api', '--method', 'POST', POLICIES, body={'name': branch, 'type': 'branch'})
    require_safe()


def names():
    return {item['name'] for item in github('secret', 'list', '--repo', repository,
                                               '--env', name, '--json', 'name')}


def fill_missing():
    for key in KEYS:
        require_safe()
        if key in names():
            continue
        print('GitHub CLI will prompt privately for ' + key, flush=True)
        # Inherit only the interactive terminal. Do not accept -b, pipes,
        # argv values or a file. GitHub CLI encrypts against the environment.
        subprocess.run(['gh', 'secret', 'set', key, '--repo', repository, '--env', name], check=True)
    require_safe()
    check(set(KEYS).issubset(names()), 'Missing environment secret.')


if __name__ == '__main__':
    check(len(sys.argv) == 1 and sys.stdin.isatty() and sys.stdout.isatty() and not os.getenv('CI')
          and not os.getenv('GH_DEBUG') and not os.getenv('DEBUG') and not os.getenv('GH_HOST'),
          'Run locally in an interactive terminal using github.com, without debugging or arguments.')
    check(subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip() == branch,
          'Check out features/lunelle-codex first.')
    try:
        prepare()
        fill_missing()
    except subprocess.CalledProcessError:
        raise SystemExit('GitHub CLI could not finish. Check owner access and the exact environment policy.') from None
    print('Verified Codex branch restriction and both secret names. No build dispatched.')
