// SPDX-License-Identifier: GPL-2.0-or-later
// Compiled in Tests/ComposerHarness only. The app never includes this host.
import UIKit
import AsyncDisplayKit
import Display
import HarnessAppContext
import ItemListUI
import NavigationBarNode
import PeerInfoData
import Postbox
import SettingsUI
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData

/// Mount the actual controller with upstream's disposable Postbox account.
/// The harness already isolates the MTProto transport on loopback.
final class CodexMenuHost: UIViewController {
    private let settings = HarnessSettings()
    private var session: Disposable?
    private var menu: ItemListController?
    private var history: WidgetHarnessListHost?
    private var historyUpdates: Disposable?
    private let args = ProcessInfo.processInfo.arguments
    private var lastSize: CGSize = .zero
    private var lastInsets = UIEdgeInsets.zero

    private func reached(_ stage: String) {
        let dir = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        try! Data(stage.utf8).write(to: dir.appendingPathComponent("menu-stage"), options: .atomic)
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.reached("scene")
        defaultNavigationBarImpl = { NavigationBarNode(presentationData: $0) }
        self.settings.useDarkTheme = self.args.contains("dark")
        self.overrideUserInterfaceStyle = self.settings.useDarkTheme ? .dark : .light
        self.view.backgroundColor = .systemGroupedBackground
        self.session = (HarnessAccount.make() |> deliverOnMainQueue).start(next: { [weak self] account in
            guard let self else { return }
            self.reached("postbox")
            let context = HarnessAccountContext(account: account, settings: self.settings)
            precondition(!context.account.testingEnvironment)
            if self.args.contains("conversation") || self.args.contains("attachment") {
                let host = WidgetHarnessListHost(context: context)
                self.history = host
                self.view.backgroundColor = context.sharedContext.currentPresentationData.with {
                    $0.theme.chat.inputPanel.panelBackgroundColor
                }
                self.view.addSubview(host.node.view)
                self.view.setNeedsLayout()
                self.view.layoutIfNeeded()
                self.reached("host")
                self.historyUpdates = host.exerciseCodexTimeline(openPhoto: self.args.contains("attachment"),
                    stage: { [weak self] in self?.reached($0) }, ready: { [weak self] in self?.ready() })
                return
            }
            self.checkProfileRows()
            self.reached("profiles")
            precondition(LunelleAppearance.icons.count == 4)
            for item in LunelleAppearance.icons { precondition(UIImage(named: item.preview) != nil) }
            self.reached("icons")
            let menu = lunelleSettingsController(context: context) as! ItemListController
            self.menu = menu
            self.addChild(menu)
            self.view.addSubview(menu.view)
            menu.didMove(toParent: self)
            self.view.setNeedsLayout()
            self.view.layoutIfNeeded()
            self.reached("mounted")
            self.exercise(tries: 100)
        })
    }

    deinit {
        self.historyUpdates?.dispose()
        self.session?.dispose()
    }

    private func ready() {
        let dir = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        try! Data("mounted".utf8).write(to: dir.appendingPathComponent("menu-ready"), options: .atomic)
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        if let history {
            history.node.frame = self.view.bounds
            history.updateLayout(size: self.view.bounds.size, topInset: self.view.safeAreaInsets.top,
                                 bottomInset: self.view.safeAreaInsets.bottom)
            return
        }
        guard let menu, let window = self.view.window else { return }
        let size = self.view.bounds.size
        let safe = self.view.safeAreaInsets
        guard size != self.lastSize || safe != self.lastInsets else { return }
        self.lastSize = size
        self.lastInsets = safe
        menu.view.frame = self.view.bounds
        let device = DeviceMetrics(screenSize: size, scale: self.traitCollection.displayScale,
                                   statusBarHeight: safe.top, onScreenNavigationHeight: safe.bottom)
        let layout = ContainerViewLayout(size: size, metrics: LayoutMetrics(widthClass: .compact,
            heightClass: .regular, orientation: .portrait, windowSize: window.bounds.size),
            deviceMetrics: device, intrinsicInsets: UIEdgeInsets(top: 0, left: 0, bottom: safe.bottom, right: 0),
            safeInsets: UIEdgeInsets(top: 0, left: safe.left, bottom: 0, right: safe.right),
            reservedCorners: .none, division: nil, additionalInsets: .zero, statusBarHeight: safe.top,
            inputHeight: nil, inputHeightIsInteractivellyChanging: false, inVoiceOver: false, presentedInFormSheet: false)
        menu.containerLayoutUpdated(layout, transition: .immediate)
    }

    // ItemList exposes the ListView protocol, not ChatHistoryListViewBackend.
    // Match the index assigned by the list, ignoring nodes being removed.
    private func item(_ index: Int, in list: ListView) -> ListViewItemNode? {
        var result: ListViewItemNode?
        list.forEachItemNode { node in
            if let item = node as? ListViewItemNode, item.index == index { result = item }
        }
        return result
    }

    private func exercise(tries: Int) {
        precondition(tries > 0, "Native switches were not mounted")
        guard let node = self.menu?.displayNode as? ItemListControllerNode,
              let toolbar = self.item(1, in: node.listNode) as? ItemListSwitchItemNode,
              let badge = self.item(4, in: node.listNode) as? ItemListSwitchItemNode else {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { [weak self] in self?.exercise(tries: tries - 1) }
            return
        }
        let next = self.args.contains("switched")
        self.reached("switches")
        if LunellePreferences.formattingToolbarEnabled == next { precondition(toolbar.accessibilityActivate()) }
        if LunelleAppearance.badgeEnabled != next { precondition(badge.accessibilityActivate()) }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) {
            self.reached("toolbar")
            precondition(LunellePreferences.formattingToolbarEnabled != next)
            self.reached("badge")
            precondition(LunelleAppearance.badgeEnabled == next)
            self.reached("callbacks")
            let privacy = self.args.contains("privacy")
            if self.args.contains("lower") || privacy {
                let scroll = ListViewScrollToItem(index: privacy ? 22 : 11, position: .top(0.0), animated: false,
                                                  curve: .Default(duration: nil), directionHint: .Down)
                node.listNode.transaction(deleteIndices: [], insertIndicesAndItems: [], updateIndicesAndItems: [],
                    options: [.Synchronous, .LowLatency], scrollToItem: scroll,
                    updateSizeAndInsets: nil, stationaryItemRange: nil, updateOpaqueState: nil)
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.25) {
                if privacy {
                    self.exercisePrivacy(node.listNode, restore: false)
                    return
                }
                let index = self.args.contains("lower") ? 19 : 7
                precondition(self.item(index, in: node.listNode) is ItemListDisclosureItemNode)
                self.ready()
            }
        }
    }

    private func exercisePrivacy(_ list: ListView, restore: Bool) {
        self.reached(restore ? "restore" : "privacy")
        let flags = LunellePrivacy.Flag.allCases
        let switches = (21...32).compactMap { self.item($0, in: list) as? ItemListSwitchItemNode }
        precondition(switches.count == flags.count && flags.count == 5)
        for (flag, control) in zip(flags, switches) {
            let before = LunellePrivacy.isEnabled(flag)
            precondition(before == (restore ? !flag.defaultValue : flag.defaultValue))
            precondition(control.accessibilityActivate())
            precondition(LunellePrivacy.isEnabled(flag) != before)
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.3) {
            if restore {
                for flag in flags { precondition(LunellePrivacy.isEnabled(flag) == flag.defaultValue) }
                self.ready()
            } else {
                self.exercisePrivacy(list, restore: true)
            }
        }
    }

    private func checkProfileRows() {
        func peer(_ number: Int64, photo: Bool) -> EnginePeer {
            let id = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(number))
            let resource = CloudPeerPhotoSizeMediaResource(datacenterId: 4, photoId: 8, sizeSpec: .small, volumeId: nil, localId: nil)
            let picture = TelegramMediaImageRepresentation(dimensions: PixelDimensions(width: 160, height: 160),
                resource: resource, progressiveSizes: [], immediateThumbnailData: nil)
            return .user(TelegramUser(id: id, accessHash: nil, firstName: "Fixture", lastName: nil,
                username: nil, phone: nil, photo: photo ? [picture] : [], botInfo: nil,
                restrictionInfo: nil, flags: [], emojiStatus: nil, usernames: [], storiesHidden: nil,
                nameColor: nil, backgroundEmojiId: nil, profileColor: nil, profileBackgroundEmojiId: nil,
                subscriberCount: nil, verificationIconFileId: nil))
        }
        let other = peer(5_123_456_789, photo: true)
        let own = peer(22, photo: false)
        func rows(_ shown: EnginePeer, _ chat: EnginePeer, saved: EnginePeer? = nil) -> [LunelleProfileMetadataRow] {
            let data = PeerInfoScreenData(peer: shown, chatPeer: chat, savedMessagesPeer: saved, cachedData: nil,
                firstWelcomeMessageText: nil, status: nil, peerNotificationSettings: nil, threadNotificationSettings: nil,
                globalNotificationSettings: nil, isContact: false, availablePanes: [], groupsInCommon: nil,
                linkedDiscussionPeer: nil, linkedMonoforumPeer: nil, linkedCommunityData: nil, members: nil,
                storyListContext: nil, storyArchiveListContext: nil, botPreviewStoryListContext: nil,
                encryptionKeyFingerprint: nil, globalSettings: nil, invitations: nil, requests: nil,
                requestsContext: nil, threadData: nil, appConfiguration: nil, isPowerSavingEnabled: nil,
                accountIsPremium: false, hasSavedMessageTags: false, hasBotPreviewItems: false,
                isPremiumRequiredForStoryPosting: false, personalChannel: nil, starsState: nil, tonState: nil,
                starsRevenueStatsState: nil, starsRevenueStatsContext: nil, revenueStatsState: nil,
                revenueStatsContext: nil, profileGiftsContext: nil, profileGiftsCollectionsContext: nil,
                premiumGiftOptions: [], webAppPermissions: nil, savedMusicContext: nil, savedMusicState: nil,
                managedByBot: nil, businessConnectedBot: nil)
            return lunelleVisibleProfileMetadata(data: data, accountPeerId: own.id, ownNetworkDC: 2,
                                                testing: false, russian: true)
        }
        precondition(rows(other, other).map(\.value) == ["5123456789", "4"])
        precondition(rows(other, other).map(\.label) == ["ID пользователя", "DC аватара (файл)"])
        precondition(rows(own, own).map(\.value) == ["22", "2"])
        precondition(rows(own, own).last?.label == "DC подключения")
        precondition(rows(other, own).isEmpty && rows(own, own, saved: other).isEmpty)
    }
}
