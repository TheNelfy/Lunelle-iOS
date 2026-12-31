// SPDX-License-Identifier: GPL-2.0-or-later
import TelegramCore
public struct PeerInfoScreenData {
    var peer: EnginePeer? = .user(TelegramUser(101))
    var chatPeer: EnginePeer? = .user(TelegramUser(101))
    var isContact = false
    var cachedData: Any? = nil
}
func peerInfoCanReportUser(_ user: TelegramUser, accountPeerId: EnginePeer.Id) -> Bool {
    // The pinned implementation filters self, deleted, bots, service and support. This fixture simulates its result.
    return user.id != accountPeerId && !user.excluded
}
