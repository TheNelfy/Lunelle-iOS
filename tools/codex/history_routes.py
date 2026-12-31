"""Bind received deletions to an optional, per-account local store."""


def history_core(p):
    core = 'TelegramCore/Sources/'
    archive = 'SettingsUI/Sources/LunelleArchiveStorage.swift'
    formats = p.read(archive).split('public struct LunelleArchiveEntry:')[0]
    assert 'enum LunelleArchiveKind:' in formats and 'enum LunelleArchiveFormat:' in formats
    p.edits[core + 'Utils/LunelleMediaTypes.swift'] = formats.replace(
        '/// Deliberately saved copies only. This module does not know message IDs, Postbox, or the network.',
        '/// Shared signature checks for opt-in history and manually saved local files.').rstrip() + '\n'
    p.replace(archive, formats, 'import Foundation\nimport TelegramCore\n\n')
    p.replace('SettingsUI/Sources/LunelleArchiveController.swift', 'import Foundation\n',
              'import Foundation\nimport TelegramCore\n')
    for file in ['LunelleHistoryStore', 'LunelleCapture']:
        p.copy('history/' + file + '.swift', core + 'Utils')
    p.copy('tests/LunelleDeletionTests.swift', 'TelegramCore/Tests/StateSync')
    replay = core + 'State/Sync/StateReplay+Messages.swift'
    p.replace(replay, '        let attributed = transaction.messageIdsForGlobalIds(ids).count', '''        let resolved = transaction.messageIdsForGlobalIds(ids)
        let attributed = resolved.count
        lunelleCaptureDeletions(transaction: transaction, mediaBox: mediaBox, ids: resolved)''')
    method = '    func applyDeleteMessages(_ ids: [MessageId]) {'
    p.replace(replay, method, method + '\n        lunelleCaptureDeletions(transaction: transaction, mediaBox: mediaBox, ids: ids)')
    confirmed = '    let deletedIds = deleteStoredMessagesAsReceivedDeletion(transaction: transaction, mediaBox: mediaBox, ids: missingIds)'
    p.replace(core + 'State/StoredMessageConfirmation.swift', confirmed,
              '    lunelleCaptureDeletions(transaction: transaction, mediaBox: mediaBox, ids: missingIds)\n' + confirmed)
