// Test doubles for the UI and read-only context boundary only, not network or purchases.
import Foundation
enum NoError: Error {}
struct Signal<T, E> {
    let value: T
    static func single(_ value: T) -> Self { Self(value: value) }
    func get() async -> T { value }
}
infix operator |>: AdditionPrecedence
func |> <A, B>(_ value: A, _ f: (A) -> B) -> B { f(value) }
func map<A, B, E>(_ f: @escaping (A) -> B) -> (Signal<A, E>) -> Signal<B, E> {
    return { .single(f($0.value)) }
}
func take<A, E>(_ count: Int) -> (Signal<A, E>) -> Signal<A, E> { { $0 } }
func combineLatest<A, B, E>(_ a: Signal<A, E>, _ b: Signal<B, E>) -> Signal<(A, B), E> { .single((a.value, b.value)) }
struct StarsAmount: Comparable {
    let value: Int64
    let nanos: Int
    init(_ v: Int64, _ n: Int = 0) { value = v; nanos = n }
    static let zero = Self(0)
    static func <(l: Self, r: Self) -> Bool { (l.value, l.nanos) < (r.value, r.nanos) }
}
struct StarsContext {
    struct State {
        struct Flags: OptionSet {
            let rawValue: Int
            static let isPendingBalance = Self(rawValue: 1)
        }
        let balance: StarsAmount
        var flags: Flags = []
    }
    var kind: String
    var state: Signal<State?, NoError>
}
struct PresentationData { var dateTimeFormat = "locale" }
func formatStarsAmountText(_ value: StarsAmount, dateTimeFormat: String) -> String { "stars/\(value.value)/\(value.nanos)/\(dateTimeFormat)" }
func formatTonAmountText(_ value: Int64, dateTimeFormat: String) -> String { "gram/\(value)/\(dateTimeFormat)" }
struct Atom {
    var disabled = false
    func with<T>(_ body: (Bool) -> T) -> T { body(disabled) }
}
struct PremiumConfiguration {
    let isPremiumDisabled: Bool
    static func with(appConfiguration: Bool) -> Self { Self(isPremiumDisabled: appConfiguration) }
}
enum TelegramEngine {
    enum EngineData { enum Item { enum Peer { struct Peer { let id: Int } } } }
}
struct EnginePeer { let id: Int }
final class EngineDataReads {
    var known = true
    var requested: [Int] = []
    func get(_ req: TelegramEngine.EngineData.Item.Peer.Peer) -> Signal<EnginePeer?, NoError> {
        requested.append(req.id)
        return .single(known ? .init(id: req.id) : nil)
    }
}
struct Engine { let data = EngineDataReads() }
struct Account { let peerId: Int }
final class View {
    var window: Int? = 1
}
final class Navigation {
    weak var topViewController: ViewController?
}
final class ViewController {
    var viewIfLoaded: View? = View()
    var navigationController: Navigation? = Navigation()
    var pushes: [String] = []
    let title: String
    init(_ title: String) { self.title = title; navigationController?.topViewController = self }
    func push(_ next: ViewController) { pushes.append(next.title) }
}
enum ProfileMode { case myProfileGifts }
enum PremiumGiftSource { case settings([Int]?) }
final class SharedAccountContext {
    func makeStarsTransactionsScreen(context: AccountContext, starsContext: StarsContext) -> ViewController {
        ViewController("transactions:\(starsContext.kind)")
    }
    func makeAccountFreezeInfoScreen(context: AccountContext) -> ViewController { ViewController("frozen") }
    func makePremiumGiftController(context: AccountContext, source: PremiumGiftSource, completion: (() -> Void)?) -> ViewController {
        precondition(completion == nil)
        return ViewController("choose-recipient")
    }
    @MainActor func pushPeerInfoController(context: AccountContext, peer: EnginePeer, mode: ProfileMode, source: ViewController, push: (ViewController) -> Void) {
        guard case .myProfileGifts = mode, source.navigationController?.topViewController === source else { return }
        push(ViewController("gifts:\(peer.id)"))
    }
}
final class AccountContext {
    let engine = Engine()
    let account: Account
    let sharedContext = SharedAccountContext()
    var starsContext: StarsContext?
    var tonContext: StarsContext?
    var currentAppConfiguration = Atom()
    var isFrozen = false
    init(peer: Int) { self.account = Account(peerId: peer) }
}
