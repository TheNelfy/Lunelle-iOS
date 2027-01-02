"""Sample only the test app's numeric internet peers. Never capture content or publish addresses."""
from collections import Counter
import ipaddress
from pathlib import Path
import re
import subprocess
import time


def seeds(root):
    source = (root / 'submodules/TelegramCore/Sources/Network/Network.swift').read_text()
    segment = source.split('let seedAddressList:')[1].split('for (id, ips) in seedAddressList')[0]
    live = segment.split('seedAddressList = [')[-1]
    result = {ipaddress.ip_address(a) for a in re.findall(r'"([a-f0-9:.]+)"', live)}
    if len(result) != 11 or ipaddress.ip_address('149.154.175.50') not in result:
        raise RuntimeError('Unexpected production seed configuration')
    return result


def category(name, known):
    if '->' not in name:
        return 'unconnected'
    remote = name.split('->', 1)[1].split(' ', 1)[0].rsplit(':', 1)[0].strip('[]')
    try:
        address = ipaddress.ip_address(remote)
    except ValueError:
        return 'unknown'
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    if address in known:
        return 'seed'
    if address.is_loopback:
        return 'loopback'
    return 'unknown'


class Observation:
    def __init__(self, bundle, launch, known):
        match = re.fullmatch(re.escape(bundle) + r':\s+([1-9][0-9]{0,8})', launch)
        self.pid = match.group(1) if match else None
        self.known = known
        self.samples = 0
        self.observed = Counter()
        self.unavailable = 0

    def add(self, data):
        records = data.splitlines()
        if records and (records[0] != 'p' + self.pid or sum(row.startswith('p') for row in records) != 1):
            raise RuntimeError('Unexpected simulator process selection')
        self.samples += 1
        for line in records:
            if line.startswith('n'):
                self.observed[category(line[1:], self.known)] += 1

    def sample(self):
        try:
            # The PID comes directly from simctl launch, with a second
            # executable check. Do not query another process after an exit.
            if not self.pid or not Path('/usr/sbin/lsof').is_file():
                self.unavailable += 1
                return
            proc = subprocess.run(['/bin/ps', '-p', self.pid, '-o', 'comm='], capture_output=True, timeout=3)
            if proc.returncode or Path(proc.stdout.decode(errors='replace').strip()).name != 'Telegram':
                self.unavailable += 1
                return
            result = subprocess.run(['/usr/sbin/lsof', '-nP', '-a', '-p', self.pid, '-i', '-Fn'],
                                    capture_output=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.unavailable += 1
            return
        if result.returncode == 0 or (result.returncode == 1 and not result.stdout and not result.stderr):
            self.add(result.stdout.decode(errors='replace'))
        else:
            self.unavailable += 1

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.sample()
            time.sleep(max(0, min(0.65, end - time.monotonic())))

    def summary(self):
        result = f'Process socket samples {self.samples}, unavailable {self.unavailable}. Observations'
        for kind in ('seed', 'loopback', 'unconnected', 'unknown'):
            result += f' {kind} {self.observed[kind]}'
        return result + '. No payload capture. Short connections and system services can be missed.'


if __name__ == '__main__':
    import sys
    known = seeds(Path(sys.argv[1]))
    fixture = Observation('test.example', 'test.example: 412', known)
    fixture.add('p412\nn127.0.0.1:123->149.154.175.50:443\nn[::1]:3->[2001:b28:f23d:f001::a]:443\n'
                'n127.0.0.1:234->192.0.2.1:443\nn[::1]:25->[::1]:80\nn*:52\n')
    assert fixture.observed == {'seed': 2, 'unknown': 1, 'loopback': 1, 'unconnected': 1}
    assert '192.0.2.1' not in fixture.summary() and '149.154' not in fixture.summary()
    assert Observation('test.example', 'other: 123', known).pid is None
    print('PASS socket classifier, pinned iOS seed list, PID restriction and aggregate-only report')
