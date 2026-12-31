@main struct NativeAccountAssetTests {
    @MainActor static func main() async {
        let context = AccountContext(peer: 71)
        let otherContext = AccountContext(peer: 92)
        let host = ViewController("menu")
        let pd = PresentationData()
        func open(_ destination: LunelleAssetDestination, _ context: AccountContext) async -> [String] {
            host.pushes.removeAll()
            await lunelleOpenAccountAsset(destination, context: context, from: host)
            return host.pushes
        }
        func check(_ expected: [String], _ actual: [String]) {
            precondition(actual == expected, "unexpected native route: \(actual)")
        }
        // No engine data never becomes a fabricated 0. Each formatter only sees its own currency.
        let empty = lunelleAssetBalances(context: context).value
        precondition(empty.starsLabel(pd, missing: "?") == "?" && empty.gramLabel(pd, missing: "?") == "?")
        precondition(!empty.canSendGift(premiumDisabled: false) && !empty.canOpenStars(premiumDisabled: false))
        check([], await open(.stars, context))
        check([], await open(.gram, context))
        check([], await open(.sendGift, context))
        context.starsContext = StarsContext(kind: "XTR-71", state: .single(.init(balance: .init(0, 27))))
        context.tonContext = StarsContext(kind: "GRAM-71", state: .single(.init(balance: .init(34211000312))))
        let actual = lunelleAssetBalances(context: context).value
        precondition(actual.starsLabel(pd, missing: "?") == "stars/0/27/locale")
        precondition(actual.gramLabel(pd, missing: "?") == "gram/34211000312/locale")
        precondition(actual.canOpenStars(premiumDisabled: false) && !actual.canOpenStars(premiumDisabled: true))
        precondition(actual.canSendGift(premiumDisabled: true))
        check(["transactions:XTR-71"], await open(.stars, context))
        check(["transactions:GRAM-71"], await open(.gram, context))
        check(["gifts:71"], await open(.myGifts, context))
        check(["gifts:92"], await open(.myGifts, otherContext))
        precondition(context.engine.data.requested == [71] && otherContext.engine.data.requested == [92])
        context.engine.data.known = false
        check([], await open(.myGifts, context))
        check(["choose-recipient"], await open(.sendGift, context))
        context.isFrozen = true
        check(["frozen"], await open(.sendGift, context))
        context.isFrozen = false
        context.starsContext?.state = .single(.init(balance: .zero))
        let zero = lunelleAssetBalances(context: context).value
        precondition(zero.starsLabel(pd, missing: "?") == "stars/0/0/locale")
        precondition(!zero.canSendGift(premiumDisabled: true) && !zero.canOpenStars(premiumDisabled: true))
        context.currentAppConfiguration.disabled = true
        check([], await open(.sendGift, context))
        context.starsContext?.state = .single(nil)
        check([], await open(.sendGift, context))
        context.starsContext?.state = .single(.init(balance: .init(321), flags: [.isPendingBalance]))
        context.tonContext?.state = .single(.init(balance: .init(123), flags: [.isPendingBalance]))
        let pending = lunelleAssetBalances(context: context).value
        precondition(pending.stars == nil && pending.gram == nil)
        check([], await open(.sendGift, context))
        let offscreen = ViewController("another")
        host.navigationController?.topViewController = offscreen
        for destination: LunelleAssetDestination in [.stars, .gram, .myGifts, .sendGift] {
            check([], await open(destination, context))
        }
        host.navigationController?.topViewController = host
        host.viewIfLoaded?.window = nil
        check([], await open(.gram, context))
        print("PASS: real route logic with local doubles: account/context isolation, native formatters, nil/zero/fractions, freeze/unavailable gates, no-op after leaving menu.")
    }
}
