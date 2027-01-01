// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import UIKit
import AsyncDisplayKit
import Display
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData
import ChatControllerInteraction
import AccountContext
import SettingsUI
import ChatMessageItem
import ChatMessageItemImpl
import ChatMessageItemCommon

func lunelleTimelineUpdates(context: AccountContext, location: ChatLocation) -> Signal<[LunelleDeletedMessage], NoError> {
    guard let peer = location.peerId, [Namespaces.Peer.CloudUser, Namespaces.Peer.CloudGroup, Namespaces.Peer.CloudChannel].contains(peer.namespace) else {
        return .single([])
    }
    let store = LunelleHistoryStore(accountPath: context.account.basePath)
    return Signal<[LunelleDeletedMessage], NoError> { subscriber in
        func refresh() {
            guard store.enabled else { subscriber.putNext([]); return }
            store.entries(peer: peer.toInt64()) { rows in
                subscriber.putNext(store.enabled ? rows ?? [] : [])
            }
        }
        // Do not delay initial chat presentation for disk access.
        subscriber.putNext([])
        let observer = NotificationCenter.default.addObserver(forName: LunelleHistoryStore.changed, object: nil, queue: .main) { note in
            if store.owns(note) { refresh() }
        }
        if store.enabled { refresh() }
        return ActionDisposable {
            NotificationCenter.default.removeObserver(observer)
        }
    } |> distinctUntilChanged
}

/// A non-message list item like a date separator. It never conforms to
/// ChatMessageItem, so message commands and selection cannot target it.
final class LunelleTimelineItem: ListViewItem, ChatHistoryItemWithHeaders {
    let record: LunelleDeletedMessage
    let presentationData: ChatPresentationData
    let header: ChatMessageDateHeader
    let context: AccountContext
    var headers: [ListViewItemHeader] { [self.header] }
    var neighborDescriptor: AnyEquatable {
        // Share the date grouping of a standalone, non-mergeable row.
        return AnyEquatable(ChatHistoryItemNeighbor.replyCount(dateHeaderId: self.header.id))
    }
    var approximateHeight: CGFloat { self.record.kind == .photo ? 245 : 92 }

    init(record: LunelleDeletedMessage, presentationData: ChatPresentationData, context: AccountContext, controllerInteraction: ChatControllerInteraction) {
        self.record = record
        self.presentationData = presentationData
        self.context = context
        self.header = ChatMessageDateHeader(timestamp: record.sent, separableThreadId: nil, scheduled: false, displayHeader: nil, presentationData: presentationData, controllerInteraction: controllerInteraction, context: context)
    }

    func nodeConfiguredForParams(async: @escaping (@escaping () -> Void) -> Void, params: ListViewItemLayoutParams, synchronousLoads: Bool, neighbors: ListViewItemNeighbors, completion: @escaping (ListViewItemNode, @escaping () -> (Signal<Void, NoError>?, (ListViewItemApply) -> Void)) -> Void) {
        Queue.mainQueue().async {
            let node = LunelleTimelineNode()
            node.layoutForParams(params, item: self, neighbors: neighbors)
            completion(node, { (nil, { _ in }) })
        }
    }

    func updateNode(async: @escaping (@escaping () -> Void) -> Void, node: @escaping () -> ListViewItemNode, params: ListViewItemLayoutParams, neighbors: ListViewItemNeighbors, animation: ListViewItemUpdateAnimation, completion: @escaping (ListViewItemNodeLayout, @escaping (ListViewItemApply) -> Void) -> Void) {
        Queue.mainQueue().async {
            guard let current = node() as? LunelleTimelineNode else { assertionFailure(); return }
            let (layout, apply) = current.prepare(self, params: params, neighbors: neighbors)
            completion(layout, { _ in apply() })
        }
    }
}

private final class LunelleTimelineNode: ListViewItemNode {
    private var item: LunelleTimelineItem?
    private var card: LunelleHistoryBubbleView?

    init() {
        super.init(layerBacked: false, rotated: true)
        self.transform = CATransform3DMakeRotation(CGFloat.pi, 0, 0, 1)
        self.canBeUsedAsScrollToItemAnchor = false
    }

    override func headers() -> [ListViewItemHeader]? { self.item?.headers }

    override func layoutForParams(_ params: ListViewItemLayoutParams, item: ListViewItem, neighbors: ListViewItemNeighbors) {
        guard let item = item as? LunelleTimelineItem else { return }
        let (layout, apply) = self.prepare(item, params: params, neighbors: neighbors)
        apply()
        self.contentSize = layout.contentSize
        self.insets = layout.insets
    }

    func prepare(_ item: LunelleTimelineItem, params: ListViewItemLayoutParams, neighbors: ListViewItemNeighbors) -> (ListViewItemNodeLayout, () -> Void) {
        let card = LunelleHistoryBubbleView(frame: .zero)
        let theme = item.presentationData.theme.theme
        card.overrideUserInterfaceStyle = theme.overallDarkAppearance ? .dark : .light
        card.tintColor = theme.rootController.navigationBar.accentTextColor
        let ru = item.presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        let store = LunelleHistoryStore(accountPath: item.context.account.basePath)
        card.configure(item.record, url: store.media(item.record), russian: ru, showChat: false, inline: true,
                       font: item.presentationData.messageFont)
        let width = max(1, params.width - params.leftInset - params.rightInset - 24)
        let size = card.systemLayoutSizeFitting(CGSize(width: width, height: 0),
            withHorizontalFittingPriority: .required, verticalFittingPriority: .fittingSizeLevel)
        card.frame = CGRect(x: params.leftInset + 12, y: 0, width: width, height: ceil(size.height))
        card.onOpen = { [weak self] in self?.openHistory() }
        let commonDate = chatItemsHaveCommonDateHeader(item.header.id, ChatHistoryItemNeighbors(neighbors).next)
        let insets = UIEdgeInsets(top: commonDate ? 0 : ChatMessageItemLayoutConstants.default.timestampHeaderHeight, left: 0, bottom: 0, right: 0)
        let layout = ListViewItemNodeLayout(contentSize: CGSize(width: params.width, height: card.frame.height), insets: insets)
        return (layout, { [weak self] in
            guard let self else { return }
            self.item = item
            self.card?.removeFromSuperview()
            self.card = card
            self.view.addSubview(card)
        })
    }

    private func openHistory() {
        guard let item, self.view.window != nil else { return }
        let store = LunelleHistoryStore(accountPath: item.context.account.basePath)
        guard store.enabled else { return }
        lunellePresentHistory(context: item.context, peer: item.record.peer, focus: item.record.id)
    }
}
