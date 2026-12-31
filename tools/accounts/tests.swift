import Foundation

@main
enum AccountChoicesTests {
    static func main() {
        func row(_ id: Int64, _ name: String = "User", _ test: Bool = false) -> LunelleAccountChoice {
            .init(id: id, isTest: test, name: name)
        }
        let src = [row(99, "Current"), row(-4, "James"), row(12, "James"), row(1, " "), row(88, "QA", true)]
        let choices = LunelleAccountChoices.visible(src, owner: 99, primary: 99, isTest: false)
        assert(choices.map { $0.id } == [99, -4, 12, 1])
        assert(LunelleAccountChoices.titles(choices, fallback: "Account") == ["Current", "James · 2", "James · 3", "Account 4"])
        assert(LunelleAccountChoices.cleanName("  A\u{202E}\nB  👋 ") == "A B 👋")
        for target in [-4, 12, 1] as [Int64] {
            assert(LunelleAccountChoices.canSwitch(target, records: src, owner: 99, primary: 99, isTest: false))
        }
        for target in [99, 88, 777] as [Int64] {
            assert(!LunelleAccountChoices.canSwitch(target, records: src, owner: 99, primary: 99, isTest: false))
        }
        for primary in [nil, 12] as [Int64?] {
            assert(LunelleAccountChoices.visible(src, owner: 99, primary: primary, isTest: false).isEmpty)
        }
        assert(!LunelleAccountChoices.canSwitch(-4, records: src.filter { $0.id != -4 }, owner: 99, primary: 99, isTest: false))
        assert(LunelleAccountChoices.visible(src.filter { $0.id != 99 }, owner: 99, primary: 99, isTest: false).isEmpty)
        assert(LunelleAccountChoices.visible(src + [row(99)], owner: 99, primary: 99, isTest: false).isEmpty)
        assert(LunelleAccountChoices.visible(src, owner: 88, primary: 88, isTest: true).map { $0.id } == [88])
        print("Account chooser synthetic tests passed.")
    }
}
