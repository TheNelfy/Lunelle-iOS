// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import Postbox

/// Limit queued open handles independently of the retention budget. An already
/// open descriptor survives the normal cache unlink. Never block a transaction
/// waiting for a reader or for the I/O queue.
private final class LunelleCachedAttachment {
    private static let slots = DispatchSemaphore(value: 24)
    private let reader: MediaBoxFileReader

    init?(_ resource: TelegramMediaResource, box: MediaBox) {
        guard !(resource is SecretFileMediaResource), (resource as? LocalFileMediaResource)?.isSecretRelated != true,
              Self.slots.wait(timeout: .now()) == .success else { return nil }
        guard let path = box.completedResourceStoragePath(id: resource.id),
              let reader = MediaBoxContent.reader(path: path), reader.contentSize > 0,
              reader.contentSize <= Int64(LunelleHistoryStore.maxFileBytes),
              resource.size == nil || resource.size == reader.contentSize else {
            Self.slots.signal()
            return nil
        }
        self.reader = reader
    }

    deinit { Self.slots.signal() }

    func bytes() -> Data? {
        guard let data = self.reader.readAll(), Int64(data.count) == self.reader.contentSize else { return nil }
        return data
    }
}

private func lunellePeerTitle(_ peer: Peer?) -> String {
    if let user = peer as? TelegramUser {
        let name = [user.firstName, user.lastName].compactMap { $0 }.joined(separator: " ")
        return name.isEmpty ? (user.username ?? "") : name
    }
    if let group = peer as? TelegramGroup { return group.title }
    if let channel = peer as? TelegramChannel { return channel.title }
    return ""
}

private func lunelleSnapshot(_ message: Message, box: MediaBox) -> LunelleDeletionDraft? {
    let id = message.id
    guard id.id > 0, id.namespace == Namespaces.Message.Cloud,
          [Namespaces.Peer.CloudUser, Namespaces.Peer.CloudGroup, Namespaces.Peer.CloudChannel].contains(id.peerId.namespace),
          let peer = message.peers[id.peerId], !isServicePeer(peer), !peer.isCopyProtectionEnabled,
          !message.flags.isSending, !message.flags.contains(.Failed), !message.isCopyProtected(),
          !message.containsSecretMedia, message.minAutoremoveOrClearTimeout == nil, message.adAttribute == nil,
          (peer as? TelegramChannel)?.restrictionInfo == nil, (peer as? TelegramUser)?.restrictionInfo == nil,
          !message.attributes.compactMap({ $0 as? TextEntitiesMessageAttribute }).contains(where: { item in
              item.entities.contains { if case .Spoiler = $0.type { return true }; return false }
          }),
          !message.attributes.contains(where: {
              $0 is RestrictedContentMessageAttribute || $0 is EphemeralMessageAttribute ||
              $0 is EphemeralReplacementMessageAttribute || $0 is EphemeralOutgoingMessageAttribute ||
              $0 is RichTextMessageAttribute || $0 is MediaSpoilerMessageAttribute
          }), message.text.utf8.count <= 128 * 1024, message.media.count <= 1 else { return nil }

    var kind = LunelleArchiveKind.text
    var formats: Set<LunelleArchiveFormat> = []
    var file: LunelleCachedAttachment?
    if let media = message.media.first {
        if let photo = media as? TelegramMediaImage {
            guard !photo.representations.isEmpty,
                  !photo.representations.contains(where: { $0.resource is SecretFileMediaResource }) else { return nil }
            kind = .photo
            formats = [.jpg, .png, .webp]
            for rep in photo.representations.sorted(by: { $0.dimensions.width > $1.dimensions.width }) {
                if let cached = LunelleCachedAttachment(rep.resource, box: box) {
                    file = cached
                    break
                }
            }
        } else if let document = media as? TelegramMediaFile {
            guard !document.isSticker, !(document.resource is SecretFileMediaResource) else { return nil }
            switch document.mimeType.lowercased().split(separator: ";").first {
            case "video/mp4": formats = [.mp4]
            case "video/quicktime": formats = [.mov]
            case "audio/ogg", "application/ogg", "audio/opus": formats = [.ogg]
            case "audio/mpeg", "audio/mp3": formats = [.mp3]
            case "audio/mp4", "audio/x-m4a", "audio/m4a": formats = [.m4a]
            case "image/jpeg": formats = [.jpg]
            case "image/png": formats = [.png]
            case "image/webp": formats = [.webp]
            case "image/gif": formats = [.gif]
            case "application/pdf": formats = [.pdf]
            case "text/plain": formats = [.txt]
            default: return nil
            }
            if !formats.isDisjoint(with: [.mp4, .mov]) {
                kind = document.isInstantVideo ? .roundVideo : .video
            } else if !formats.isDisjoint(with: [.ogg, .mp3, .m4a]) {
                kind = document.isVoice ? .voice : .audio
            } else if !formats.isDisjoint(with: [.jpg, .png, .webp, .gif]) {
                kind = .photo
            } else {
                kind = .file
            }
            file = LunelleCachedAttachment(document.resource, box: box)
        } else if !(media is TelegramMediaWebpage) {
            return nil
        }
    }
    guard kind != .text || !message.text.isEmpty else { return nil }
    return LunelleDeletionDraft(peer: id.peerId.toInt64(), message: id.id, thread: message.threadId,
        chat: lunellePeerTitle(peer), author: lunellePeerTitle(message.author), incoming: message.flags.contains(.Incoming),
        sent: message.timestamp, text: message.text, kind: kind, allowed: formats, read: file?.bytes)
}

/// Only explicit incoming deletes and the confirmed missing subset of a
/// history check. Never infer deletion from cache eviction or a reset hole.
func lunelleCaptureDeletions(transaction: Transaction, mediaBox: MediaBox, ids: [MessageId]) {
    guard !ids.isEmpty, let store = LunelleHistoryStore.forMediaPath(mediaBox.basePath) else { return }
    store.capture(afterCommit: transaction.afterCommit) {
        var unique = Set<MessageId>()
        var drafts: [LunelleDeletionDraft] = []
        for id in ids.suffix(LunelleHistoryStore.maxEntries) where unique.insert(id).inserted {
            guard let message = transaction.getMessage(id), let draft = lunelleSnapshot(message, box: mediaBox) else { continue }
            drafts.append(draft)
        }
        return drafts
    }
}
