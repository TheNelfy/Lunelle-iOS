"""Project local deletion records into the native list as independent non-message rows."""


def timeline(p):
    ui = 'TelegramUI/Sources'
    p.copy('timeline/LunelleTimeline.swift', ui)
    p.copy('timeline/LunelleTimelineItem.swift', ui)
    model = 'TelegramUI/Components/Chat/ChatHistoryEntry/Sources/ChatHistoryEntry.swift'
    p.replace(model, '    case UnreadEntry(EngineMessage.Index, ChatPresentationData)', '''    case LunelleDeletion(EngineMessage.Index, LunelleDeletedMessage, ChatPresentationData)
    case UnreadEntry(EngineMessage.Index, ChatPresentationData)''')
    p.replace(model, '        case .UnreadEntry:\n            return UInt64(4) << 40', '''        case let .LunelleDeletion(_, record, _):
            // Per-peer cloud ids, with a disjoint row tag. These are never
            // MessageEntry values and are never reconstructed as a Message.
            return (UInt64(8) << 40) | UInt64(UInt32(bitPattern: record.message))
        case .UnreadEntry:
            return UInt64(4) << 40''')
    for spacing in (8, 12):
        anchor = '\n' + ' '*spacing + 'case let .UnreadEntry(index, _):'
        p.replace(model, anchor, anchor[:-1] + ', let .LunelleDeletion(index, _, _):')
    p.replace(model, '            case let .UnreadEntry(lhsIndex, lhsPresentationData):', '''            case let .LunelleDeletion(index, record, presentation):
                guard case let .LunelleDeletion(otherIndex, other, otherPresentation) = rhs else { return false }
                return index == otherIndex && record == other && presentation === otherPresentation
            case let .UnreadEntry(lhsIndex, lhsPresentationData):''')
    listing = ui + '/ChatHistoryListNode.swift'
    for op in ('Insert', 'Update'):
        anchor = ('            case let .UnreadEntry(_, presentationData):\n'
                  f'                return ChatHistoryListView{op}Item(index: entry.index, previousIndex: entry.previousIndex, stableId: entry.entry.stableId, item: ChatUnreadItem(')
        p.replace(listing, anchor, '''            case let .LunelleDeletion(_, record, presentationData):
                let item = LunelleTimelineItem(record: record, presentationData: presentationData, context: context, controllerInteraction: controllerInteraction)
''' + f'                return ChatHistoryListView{op}Item(index: entry.index, previousIndex: entry.previousIndex, stableId: entry.entry.stableId, item: item, directionHint: entry.directionHint)\n' + anchor)
    p.replace(listing, '        let messageViewQueue = Queue.mainQueue()', '''        let localHistory: Signal<[LunelleDeletedMessage], NoError>
        if mode == .bubbles && tag == nil {
            switch subject {
            case nil, .message:
                localHistory = lunelleTimelineUpdates(context: context, location: chatLocation)
            default:
                localHistory = .single([])
            }
        } else {
            localHistory = .single([])
        }
        let mediaAndLocalHistory: Signal<([MessageId: ChatUpdatingMessageMedia], [LunelleDeletedMessage]), NoError> = combineLatest(updatingMedia, localHistory)
        let messageViewQueue = Queue.mainQueue()''')
    p.replace(listing, '            updatingMedia |> debug_measureTimeToFirstEvent(label: "chatHistoryNode_updatingMedia")',
              '            mediaAndLocalHistory |> debug_measureTimeToFirstEvent(label: "chatHistoryNode_updatingMedia")')
    p.replace(listing, 'update, chatPresentationData, selectedMessages, updatingMedia, networkType,',
              'update, chatPresentationData, selectedMessages, mediaAndLocalHistory, networkType,')
    p.replace(listing, '            let (animatedEmojiStickers, premiumGiftStickers, tonGiftStickers) = animatedEmojiAndGiftStickers',
              '''            let (updatingMedia, localHistory) = mediaAndLocalHistory
            let (animatedEmojiStickers, premiumGiftStickers, tonGiftStickers) = animatedEmojiAndGiftStickers''')
    p.replace(listing, '                    currentState: previousChatHistoryEntriesForViewState,',
              '''                    currentState: previousChatHistoryEntriesForViewState,
                    lunelleHistory: localHistory,''')

    entries = ui + '/ChatHistoryEntriesForView.swift'
    p.replace(entries, '    currentState: ChatHistoryEntriesForViewState,',
              '    currentState: ChatHistoryEntriesForViewState,\n    lunelleHistory: [LunelleDeletedMessage],')
    p.replace(entries, '    if reverse {\n        return (entries.reversed(), currentState)', '''    if !lunelleHistory.isEmpty, !presentationData.isPreview, !view.isLoading, !entries.isEmpty,
       let peerId = location.peerId, let peer = chatPeer ?? view.entries.first?.message.peers[peerId],
       peer.id == peerId, !peer.isCopyProtectionEnabled, !isServicePeer(peer) {
        let loaded = view.entries.compactMap { entry -> LunelleTimeline.Position? in
            let message = entry.message
            guard message.id.peerId == peerId && message.id.namespace == Namespaces.Message.Cloud else { return nil }
            return LunelleTimeline.Position(date: message.timestamp, id: message.id.id)
        }
        let rows = LunelleTimeline.rows(lunelleHistory, peer: peerId.toInt64(), thread: location.threadId, loaded: loaded,
            hasEarlier: view.holeEarlier || view.earlierId != nil, hasLater: view.holeLater || view.laterId != nil)
        var cursor = 0
        for row in rows {
            let id = MessageId(peerId: peerId, namespace: Namespaces.Message.Cloud, id: row.message)
            let index = MessageIndex(id: id, timestamp: row.sent)
            while cursor < entries.count && entries[cursor].index <= index { cursor += 1 }
            entries.insert(.LunelleDeletion(index, row, presentationData), at: cursor)
            cursor += 1
        }
    }

    if reverse {
        return (entries.reversed(), currentState)''')
