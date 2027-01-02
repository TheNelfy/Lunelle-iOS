// SPDX-License-Identifier: GPL-2.0-or-later
// Appended to the upstream WidgetHarnessListHost in the disposable host only.
// Keep its real chat interaction, text nodes, wrapper rotation and date headers.
extension WidgetHarnessListHost {
    func exerciseCodexTimeline(openPhoto: Bool, stage: @escaping (String) -> Void,
                               ready: @escaping () -> Void) -> Disposable {
        let observation = MetaDisposable()
        let peer = Self.chatPeer.id
        let folder = self.context.account.basePath
        let store = LunelleHistoryStore(accountPath: folder)
        let time = Int32(Date().timeIntervalSince1970) / 3600 * 3600 - 3600
        func messageId(_ id: Int32) -> EngineMessage.Id {
            EngineMessage.Id(peerId: peer, namespace: Namespaces.Message.Cloud, id: id)
        }
        // Encode the local index as the store reads it. No constructors,
        // filesystem hooks or account overrides are added to TelegramCore.
        let png = try! Data(contentsOf: Bundle.main.url(forResource: "LunelleRoastPreview@3x", withExtension: "png")!)
        let imageId = UUID()
        func record(_ id: Int32, text: String, photo: Bool, owner: Int64) -> [String: Any] {
            var value: [String: Any] = [
                "id": (photo ? imageId : UUID()).uuidString, "peer": owner, "message": id,
                "chat": "Studio", "author": "Anna", "incoming": photo, "sent": time + id * 60,
                "removed": Date().timeIntervalSinceReferenceDate, "text": text,
                "kind": photo ? "photo" : "text", "bytes": photo ? png.count : 0
            ]
            if photo { value["format"] = "png" }
            return value
        }
        let index = [
            record(3, text: "Violet", photo: true, owner: peer.toInt64()),
            record(2, text: "Let's use the new icon.", photo: false, owner: peer.toInt64()),
            record(2, text: "Other chat", photo: false, owner: self.context.account.peerId.toInt64())
        ]
        store.setEnabled(true) { ok in
            precondition(ok)
            let root = URL(fileURLWithPath: folder, isDirectory: true).appendingPathComponent("LunelleDeletions-v1")
            try! png.write(to: root.appendingPathComponent(imageId.uuidString + ".png"), options: .atomic)
            try! JSONSerialization.data(withJSONObject: index).write(to: root.appendingPathComponent("index.json"), options: .atomic)
            stage("seeded")
            let updates = lunelleTimelineUpdates(context: self.context, location: .peer(id: peer))
            observation.set((updates |> filter { !$0.isEmpty } |> take(1) |> deliverOnMainQueue).start(next: { values in
                let loaded = [Int32(1), 4].map { LunelleTimeline.Position(date: time + $0 * 60, id: $0) }
                let rows = LunelleTimeline.rows(values, peer: peer.toInt64(), thread: nil, loaded: loaded,
                                                hasEarlier: true, hasLater: true)
                precondition(values.count == 2 && rows.map(\.message) == [2, 3])
                precondition(store.media(rows[1]).flatMap { try? Data(contentsOf: $0) } == png)
                stage("projected")
                var peers = EngineSimpleDictionary<EnginePeer.Id, EngineRawPeer>()
                peers[peer] = Self.chatPeer
                let texts = ["Which color?", "The previous reply", "A photo", "I like that one."]
                let originals = texts.enumerated().map { offset, text -> ChatMessageItemImpl in
                    let id = Int32(offset + 1)
                    let message = EngineRawMessage(stableId: UInt32(id), stableVersion: 0, id: messageId(id),
                        globallyUniqueId: nil, groupingKey: nil, groupInfo: nil, threadId: nil, timestamp: time + id * 60,
                        flags: [.Incoming], tags: [], globalTags: [], localTags: [], customTags: [], forwardInfo: nil,
                        author: Self.chatPeer, text: text, attributes: [], media: [], peers: peers,
                        associatedMessages: EngineSimpleDictionary(), associatedMessageIds: [], associatedMedia: [:],
                        associatedThreadInfo: nil, associatedStories: [:])
                    return self.makeItem(message) as! ChatMessageItemImpl
                }
                let presentation = originals[0].presentationData
                let live = originals.reversed().enumerated().map { offset, item in
                    let stable = ChatHistoryEntry.MessageEntry(item.content.firstMessage, presentation, true,
                        nil, .none, ChatMessageEntryAttributes()).stableId
                    return ChatHistoryListViewInsertItem(index: offset, previousIndex: nil, stableId: stable,
                                                          item: item, directionHint: nil)
                }
                self.listView.chatHistoryTransaction(deleteIndices: [], insertIndicesAndItems: live,
                    updateIndicesAndItems: [], options: [.Synchronous, .LowLatency],
                    scrollToItem: ListViewScrollToItem(index: 0, position: .top(0.0), animated: false,
                                                       curve: .Default(duration: nil), directionHint: .Up),
                    updateOpaqueState: nil)
                let inserted = rows.reversed().enumerated().map { offset, record -> ChatHistoryListViewInsertItem in
                    let idx = EngineMessage.Index(id: messageId(record.message), timestamp: record.sent)
                    let entry = ChatHistoryEntry.LunelleDeletion(idx, record, presentation)
                    let item = LunelleTimelineItem(record: record, presentationData: presentation,
                        context: self.context, controllerInteraction: self.controllerInteraction!)
                    precondition(entry.index == idx && entry.firstIndex == idx)
                    precondition(!live.contains(where: { $0.stableId == entry.stableId }))
                    return ChatHistoryListViewInsertItem(index: offset + 1, previousIndex: nil, stableId: entry.stableId,
                                                          item: item, directionHint: nil)
                }
                precondition(inserted[0].stableId != inserted[1].stableId)
                self.listView.chatHistoryTransaction(
                    deleteIndices: [1, 2].map { ListViewDeleteItem(index: $0, directionHint: nil) },
                    insertIndicesAndItems: inserted, updateIndicesAndItems: [],
                    options: [.Synchronous, .LowLatency], updateOpaqueState: nil)
                stage("inserted")
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) {
                    let updates = inserted.map {
                        ChatHistoryListViewUpdateItem(index: $0.index, previousIndex: $0.index,
                            stableId: $0.stableId, item: $0.item, directionHint: nil)
                    }
                    self.listView.chatHistoryTransaction(deleteIndices: [], insertIndicesAndItems: [],
                        updateIndicesAndItems: updates, options: [.Synchronous, .LowLatency], updateOpaqueState: nil)
                    stage("updated")
                    self.verifyCodexTimeline(openPhoto: openPhoto, stage: stage, ready: ready, tries: 60)
                }
            }))
        }
        return observation
    }

    private func verifyCodexTimeline(openPhoto: Bool, stage: @escaping (String) -> Void,
                                     ready: @escaping () -> Void, tries: Int) {
        precondition(tries > 0)
        func containsPhoto(_ view: UIView) -> Bool {
            if let image = view as? UIImageView, !image.isHidden, image.image != nil, image.bounds.height > 80 {
                return true
            }
            return view.subviews.contains(where: containsPhoto)
        }
        let nodes = (0 ..< 4).compactMap { self.listView.itemNodeAtIndex($0) }
        let cards = nodes.flatMap { $0.view.subviews.compactMap { $0 as? LunelleHistoryBubbleView } }
        guard nodes.count == 4, cards.count == 2, containsPhoto(cards[0]) else {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) {
                self.verifyCodexTimeline(openPhoto: openPhoto, stage: stage, ready: ready, tries: tries - 1)
            }
            return
        }
        let frames = nodes.map { $0.view.convert($0.view.bounds, to: nil) }
        precondition(frames.allSatisfy { $0.height > 15 && $0.width > 100 })
        for (newer, older) in zip(frames, frames.dropFirst()) {
            precondition(newer.minY >= older.maxY - 1.0)
        }
        precondition(cards[0].accessibilityLabel?.contains("Violet") == true)
        precondition(cards[1].accessibilityLabel?.contains("new icon") == true)
        precondition(cards.allSatisfy { $0.window != nil && $0.onOpen != nil })
        stage("verified")
        guard openPhoto else { ready(); return }
        precondition(cards[0].accessibilityActivate())
        stage("opened")
        self.verifyCodexPreview(ready: ready, tries: 100)
    }

    private func verifyCodexPreview(ready: @escaping () -> Void, tries: Int) {
        precondition(tries > 0)
        guard let nav = self.node.view.window?.rootViewController?.presentedViewController as? UINavigationController,
              let archive = nav.viewControllers.first as? UITableViewController,
              archive.tableView.numberOfRows(inSection: 1) == 2,
              let preview = (nav.presentedViewController ?? archive.presentedViewController) as? QLPreviewController,
              let url = preview.currentPreviewItem?.previewItemURL, url.pathExtension == "png",
              preview.view.window != nil else {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { self.verifyCodexPreview(ready: ready, tries: tries - 1) }
            return
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { ready() }
    }
}
