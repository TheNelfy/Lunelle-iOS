// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import XCTest
import Postbox
import TelegramApi
@testable import TelegramCore

/// Exercise the actual state replay and Postbox on both Telegram sync engines.
final class LunelleDeletionTests: StateSyncTestCase {
    private func open(enabled: Bool = true) throws -> LunelleHistoryStore {
        let store = try XCTUnwrap(LunelleHistoryStore.forMediaPath(self.fixture.postbox.mediaBox.basePath))
        XCTAssertFalse(store.enabled)
        if enabled {
            let finished = self.expectation(description: "opt in")
            store.setEnabled(true) { ok in XCTAssertTrue(ok); finished.fulfill() }
            self.wait(for: [finished], timeout: 5.0)
        }
        return store
    }

    private func read(_ store: LunelleHistoryStore) -> [LunelleDeletedMessage] {
        let finished = self.expectation(description: "read snapshots")
        var entries: [LunelleDeletedMessage] = []
        store.entries(peer: nil) { rows in
            XCTAssertNotNil(rows)
            entries = rows ?? []
            finished.fulfill()
        }
        self.wait(for: [finished], timeout: 5.0)
        return entries
    }

    private func delete(_ ids: [Int32]) {
        self.launchIdle()
        self.server.push(StateSyncApi.updates([
            .updateDeleteMessages(.init(messages: ids, pts: 101, ptsCount: 1))
        ], date: self.baseDate + 10, seq: 0))
        self.drainOperationQueue()
        XCTAssertEqual(self.fixture.accountState()?.state?.pts, 101)
    }

    func testCodexOptOutStillDeletesFromCloudHistory() throws {
        let store = try self.open(enabled: false)
        self.fixture.seedAccount(state: self.state(pts: 100))
        let peer = self.seedUserChat(209)
        self.fixture.storeMessage(peerId: peer, id: 31, timestamp: self.baseDate, authorId: peer, text: "not retained")
        self.delete([31])
        XCTAssertNil(self.fixture.message(self.messageId(peer, 31)))
        XCTAssertTrue(self.read(store).isEmpty)
    }

    func testCodexReceivedDeletionRetainsCompleteCachedPhotoAndCaption() throws {
        let store = try self.open()
        self.fixture.seedAccount(state: self.state(pts: 100))
        let peer = self.seedUserChat(210)
        let bytes = try XCTUnwrap(Data(base64Encoded: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
        let resource = LocalFileMediaResource(fileId: 8181, size: Int64(bytes.count))
        self.fixture.postbox.mediaBox.storeResourceData(resource.id, data: bytes, synchronous: true)
        let representation = TelegramMediaImageRepresentation(dimensions: PixelDimensions(width: 1, height: 1), resource: resource, progressiveSizes: [], immediateThumbnailData: nil)
        let photo = TelegramMediaImage(imageId: MediaId(namespace: Namespaces.Media.CloudImage, id: 10), representations: [representation],
                                       immediateThumbnailData: nil, reference: nil, partialReference: nil, flags: [])
        self.fixture.storeMessage(peerId: peer, id: 32, timestamp: self.baseDate, authorId: peer, text: "caption", media: [photo])
        self.delete([32])
        XCTAssertNil(self.fixture.message(self.messageId(peer, 32)))
        let rows = self.read(store)
        XCTAssertEqual(rows.map { $0.text }, ["caption"])
        let item = try XCTUnwrap(rows.first)
        XCTAssertEqual(item.peer, peer.toInt64())
        XCTAssertEqual(item.kind, .photo)
        XCTAssertEqual(item.format, .png)
        let url = try XCTUnwrap(store.media(item))
        XCTAssertEqual(try Data(contentsOf: url), bytes)
    }

    func testCodexTTLAndProtectedMessagesNeverEnterHistory() throws {
        let store = try self.open()
        self.fixture.seedAccount(state: self.state(pts: 100))
        let user = self.seedUserChat(211)
        self.fixture.transaction { transaction -> Void in
            for id: Int32 in 1...3 {
                let attributes: [MessageAttribute] = id == 1 ? [AutoremoveTimeoutMessageAttribute(timeout: 7200, countdownBeginTime: nil)] : []
                let message = StoreMessage(id: self.messageId(user, id), customStableId: nil, globallyUniqueId: nil, groupingKey: nil,
                    threadId: nil, timestamp: self.baseDate + id, flags: id == 2 ? [.Incoming, .CopyProtected] : [.Incoming],
                    tags: [], globalTags: [], localTags: [], forwardInfo: nil, authorId: user, text: "record \(id)", attributes: attributes, media: [])
                let _ = transaction.addMessages([message], location: .UpperHistoryBlock)
            }
        }
        self.delete([1, 2, 3])
        XCTAssertEqual(self.read(store).map { $0.text }, ["record 3"])
    }

    func testCodexChannelUsesPeerAndThread() throws {
        let store = try self.open()
        self.fixture.seedAccount(state: self.state(pts: 100))
        let peer = self.seedChannel(310, pts: 50, storedMessageId: nil)
        self.fixture.storeMessage(peerId: peer, id: 33, timestamp: self.baseDate, authorId: peer, text: "post")
        self.launchIdle()
        self.server.push(StateSyncApi.updates([
            StateSyncApi.updateDeleteChannelMessages(channelId: 310, messages: [33], pts: 51, ptsCount: 1)
        ], date: self.baseDate + 2, seq: 0))
        self.drainOperationQueue()
        XCTAssertNil(self.fixture.message(self.messageId(peer, 33)))
        XCTAssertEqual(self.fixture.channelState(peer)?.pts, 51)
        let row = try XCTUnwrap(self.read(store).first)
        XCTAssertEqual(row.peer, peer.toInt64())
        XCTAssertEqual(row.thread, 1)
        XCTAssertEqual(row.message, 33)
    }
}
