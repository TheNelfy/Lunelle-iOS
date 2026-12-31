import Display
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData
import TelegramStringFormatting
import AccountContext

enum LunelleAssetDestination: Equatable {
    case stars, gram, myGifts, sendGift
}

// Just account-scoped engine state; no defaults, wallet addresses, persisted amounts or fabricated zero.
struct LunelleBalanceSnapshot {
    let stars: StarsAmount?
    let gram: StarsAmount?

    func starsLabel(_ pd: PresentationData, missing: String) -> String {
        return self.stars.map { formatStarsAmountText($0, dateTimeFormat: pd.dateTimeFormat) } ?? missing
    }
    func gramLabel(_ pd: PresentationData, missing: String) -> String {
        return self.gram.map { formatTonAmountText($0.value, dateTimeFormat: pd.dateTimeFormat) } ?? missing
    }
    func canOpenStars(premiumDisabled: Bool) -> Bool {
        guard let stars = self.stars else { return false }
        return !premiumDisabled || stars.value != 0
    }
    func canSendGift(premiumDisabled: Bool) -> Bool {
        guard let stars = self.stars else { return false }
        return !premiumDisabled || stars > StarsAmount.zero
    }
}

private func lunelleConfirmedBalance(_ state: StarsContext.State?) -> StarsAmount? {
    guard let state, !state.flags.contains(.isPendingBalance) else { return nil }
    return state.balance
}

func lunelleAssetBalances(context: AccountContext) -> Signal<LunelleBalanceSnapshot, NoError> {
    let stars: Signal<StarsContext.State?, NoError> = context.starsContext?.state ?? .single(nil)
    let gram: Signal<StarsContext.State?, NoError> = context.tonContext?.state ?? .single(nil)
    return combineLatest(stars, gram)
    |> map { starsState, gramState in
        LunelleBalanceSnapshot(stars: lunelleConfirmedBalance(starsState), gram: lunelleConfirmedBalance(gramState))
    }
}

// Every sensitive operation stays in an unmodified native destination. Merely selecting
// any shortcut cannot send an item, top up, sign, withdraw, or spend.
@MainActor
func lunelleOpenAccountAsset(_ destination: LunelleAssetDestination, context: AccountContext, from host: ViewController) async {
    func stillOnMenu() -> Bool {
        guard let navigation = host.navigationController, host.viewIfLoaded?.window != nil else { return false }
        return navigation.topViewController === host
    }
    guard stillOnMenu() else { return }
    switch destination {
    case .stars:
        guard let stars = context.starsContext else { return }
        host.push(context.sharedContext.makeStarsTransactionsScreen(context: context, starsContext: stars))
    case .gram:
        guard let gram = context.tonContext else { return }
        host.push(context.sharedContext.makeStarsTransactionsScreen(context: context, starsContext: gram))
    case .myGifts:
        guard let peer = await context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)).get(), stillOnMenu() else { return }
        context.sharedContext.pushPeerInfoController(context: context, peer: peer, mode: .myProfileGifts, source: host, push: { [weak host] controller in
            guard let host, host.navigationController?.topViewController === host else { return }
            host.push(controller)
        })
    case .sendGift:
        // Observe the same configuration/balance and freeze gates as native Settings.
        guard let stars = context.starsContext,
              let balance = lunelleConfirmedBalance(await (stars.state |> take(1)).get()), stillOnMenu() else { return }
        let disabled = PremiumConfiguration.with(appConfiguration: context.currentAppConfiguration.with { $0 }).isPremiumDisabled
        guard LunelleBalanceSnapshot(stars: balance, gram: nil).canSendGift(premiumDisabled: disabled) else { return }
        if context.isFrozen {
            host.push(context.sharedContext.makeAccountFreezeInfoScreen(context: context))
        } else {
            host.push(context.sharedContext.makePremiumGiftController(context: context, source: .settings(nil), completion: nil))
        }
    }
}
