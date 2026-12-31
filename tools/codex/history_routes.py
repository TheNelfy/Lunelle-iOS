"""Bind received deletions to an optional, per-account local store."""
from pathlib import Path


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


def history_ui(p, menu):
    for file in sorted((Path(__file__).parent/'history').glob('LunelleHistory*.swift')):
        if file.name == 'LunelleHistoryStore.swift':
            continue
        p.copy('history/' + file.name, 'SettingsUI/Sources')
    p.replace(menu, '        case archive(String)', '''        case history(String)
        case archive(String)''')
    p.replace(menu, '        case let .archive(title):', '''        case let .history(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: UIImage(systemName: "trash"), title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                lunellePresentHistory(context: model.context)
            })
        case let .archive(title):''')
    p.section(menu, '        entries.append(LunelleSettingsEntry(stableId: 30,', '        entries.append(LunelleSettingsEntry(stableId: 640,',
              '''        entries.append(LunelleSettingsEntry(stableId: 30, section: 3, content: .header(tr("НА ЭТОМ УСТРОЙСТВЕ", "ON THIS DEVICE"))))
        entries.append(LunelleSettingsEntry(stableId: 31, section: 3, content: .history(tr("История удалений", "Deletion history"))))
        entries.append(LunelleSettingsEntry(stableId: 32, section: 3, content: .archive(tr("Сохранённые вручную", "Manually saved"))))
        entries.append(LunelleSettingsEntry(stableId: 33, section: 3, content: .backup(lunelleAppearanceBackupTitle(pd.strings))))
        entries.append(LunelleSettingsEntry(stableId: 34, section: 3, content: .footer(tr("История удалений включается отдельно для каждого аккаунта. Копия оформления сохраняет только настройки внешнего вида.", "Enable deletion history separately for each account. Appearance backups contain only visual settings."))))
''')
    chat = 'TelegramUI/Sources/ChatController.swift'
    marker = '                        if ChatRecentActionsController.lunelleAllowsModeration(EnginePeer(peer)) {'
    p.replace(chat, marker, '''                        if [Namespaces.Peer.CloudUser, Namespaces.Peer.CloudGroup, Namespaces.Peer.CloudChannel].contains(peer.id.namespace), !isServicePeer(peer) {
                            let ru = strongSelf.presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru")
                            items.append(.action(ContextMenuActionItem(text: ru ? "История удалений" : "Deletion history", icon: { theme in
                                return UIImage(systemName: "trash")?.withTintColor(theme.contextMenu.primaryColor, renderingMode: .alwaysOriginal)
                            }, action: { [weak self] _, finish in
                                finish(.dismissWithoutContent)
                                guard let self, case let .peer(currentId) = self.chatLocation, currentId == peer.id else { return }
                                self.view.endEditing(true)
                                lunellePresentHistory(context: self.context, peer: currentId.toInt64())
                            })))
                        }

''' + marker)
    p.replace('SettingsUI/BUILD', '        "//submodules/NotificationSoundSelectionUI:NotificationSoundSelectionUI",', '''        "//submodules/OpusBinding:OpusBinding",
        "//submodules/NotificationSoundSelectionUI:NotificationSoundSelectionUI",''')
    prototype = '- (int32_t)read:(void *)pcmData bufSize:(int)bufSize;'
    p.replace('OpusBinding/PublicHeaders/OpusBinding/OggOpusReader.h', prototype, prototype + '''
- (int32_t)lunelleReadLeft:(float *)left right:(float *)right frames:(int)frames NS_SWIFT_NAME(lunelleRead(left:right:frames:));''')
    anchor = '- (int32_t)read:(void *)pcmData bufSize:(int)bufSize {'
    p.replace('OpusBinding/Sources/OggOpusReader.m', anchor, '''// Decode through the bundled libopusfile. Stereo output also handles mono
// and chained streams whose channel count changes mid-file.
- (int32_t)lunelleReadLeft:(float *)left right:(float *)right frames:(int)frames {
    if (frames < 1 || frames > 5760) return -1;
    float pcm[5760 * 2];
    int samples = op_read_float_stereo(_opusFile, pcm, frames * 2);
    for (int i = 0; i < samples; ++i) {
        left[i] = pcm[2 * i];
        right[i] = pcm[2 * i + 1];
    }
    return samples;
}

''' + anchor)
