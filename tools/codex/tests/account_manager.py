"""Exercise the exact production transaction with the upstream disposable AccountManager."""
from pathlib import Path
from textwrap import dedent, indent


def prepare(root):
    # AccountContext depends on TelegramCore, so the latter's tests cannot
    # depend on the former. Compile the two unmodified units of backup logic
    # in the test target. Neither Security nor live account startup is used.
    source = root / 'submodules/AccountContext/Sources'
    tests = root / 'submodules/TelegramCore/Tests/StateSync'
    recovery = (source / 'LunelleAccountRecovery.swift').read_text()
    start = '                        let restored = shared.accountManager.transaction { transaction -> Int in'
    end = '                        let _ = (restored |> deliverOnMainQueue)'
    if recovery.count(start) != 1 or recovery.count(end) != 1:
        raise ValueError('Check the native account recovery transaction')
    transaction = dedent(recovery[recovery.index(start):recovery.index(end)]).rstrip()
    if not transaction.endswith('return pending.count\n}'):
        raise ValueError('Unexpected transaction boundary')
    name = 'LunelleAccountManagerTests.swift'
    template = Path(__file__).with_name(name).read_text()
    marker = '        // INSERT_THE_APPLICATION_RESTORE_TRANSACTION'
    if template.count(marker) != 1:
        raise ValueError('Unexpected account manager test marker')
    with (tests / name).open('x') as test:
        test.write(template.replace(marker, indent(transaction, '        ')))
    with (tests / 'LunelleAccountBackup.swift').open('x') as model:
        model.write((source / 'LunelleAccountBackup.swift').read_text())
    return tests / name
