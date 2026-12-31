// SPDX-License-Identifier: GPL-2.0-or-later
import TelegramCore

public struct LunelleProfileMetadataRow {
    public let id: String
    public let label: String
    public let value: String
}

// Only read the peer already passed to the currently visible native profile.
// Do not resolve any identifier, request profile data, or infer a user's location.
public func lunelleVisibleProfileMetadata(
    data: PeerInfoScreenData?,
    accountPeerId: EnginePeer.Id,
    ownNetworkDC: Int,
    testing: Bool,
    russian: Bool
) -> [LunelleProfileMetadataRow] {
    guard let data, data.savedMessagesPeer == nil,
          let peer = data.peer, let chatPeer = data.chatPeer, peer.id == chatPeer.id else { return [] }

    func tr(_ r: String, _ e: String) -> String { russian ? r : e }
    let kind: LunelleMetadataCore.Kind
    let label: String
    switch peer {
    case .user:
        kind = .user
        label = tr("ID пользователя", "User ID")
    case .legacyGroup:
        kind = .group
        label = tr("ID группы", "Group ID")
    case let .channel(channel):
        if channel.flags.contains(.isMonoforum) {
            kind = .monoforum
            label = tr("ID прямых сообщений канала", "Channel direct messages ID")
        } else {
            kind = .channel
            label = tr("ID канала / супергруппы", "Channel / supergroup ID")
        }
    default:
        return []
    }
    guard let id = LunelleMetadataCore.dialogID(peer.id.id._internalGetInt64Value(), kind: kind) else { return [] }
    var result = [LunelleProfileMetadataRow(id: "lunelle.peerID", label: label, value: id)]
    if peer.id == accountPeerId, let dc = LunelleMetadataCore.dc(ownNetworkDC) {
        result.append(.init(id: "lunelle.connectionDC", label: testing ? tr("DC подключения (тест)", "Connection DC (test)") : tr("DC подключения", "Connection DC"), value: dc))
    }
    // This is file metadata, not the other person's account/session DC.
    // No fallback to a phone number, address, or another person's account state.
    if let photo = peer.smallProfileImage,
       let resource = photo.resource as? CloudPeerPhotoSizeMediaResource,
       let dc = LunelleMetadataCore.dc(resource.datacenterId) {
        result.append(.init(id: "lunelle.avatarDC", label: tr("DC аватара (файл)", "Avatar DC (file)"), value: dc))
    }
    return result
}
