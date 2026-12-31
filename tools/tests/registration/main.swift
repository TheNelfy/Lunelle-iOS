// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import TelegramCore

var checks = 0
func expect(_ actual: String?, _ expected: String?, line: Int = #line) {
    checks += 1
    precondition(actual == expected, "registration-month mismatch on line \(line): \(String(describing: actual))")
}
var cal = Calendar(identifier: .gregorian)
cal.timeZone = TimeZone(secondsFromGMT: 0)!
let now = cal.date(from: DateComponents(year: 2026, month: 3, day: 1))!
for year in 2012...2027 {
    for month in 0...13 {
        let canonical = String(format: "%02d.%04d", month, year)
        let valid = (1...12).contains(month) && year >= 2013 && (year < 2026 || year == 2026 && month <= 3)
        for raw in [canonical, "\(month).\(year)"] {
            expect(LunelleRegistrationMonth.display(raw, asOf: now), valid ? canonical : nil)
        }
    }
}
for value: String? in [nil, "", "1", "3.26", "003.2023", "-1.2023", "+1.2023", " 3.2023", "3.2023 ", "3.2023\n", "03。2021", "٣.٢٠٢٠", "０３.２０２３", "3..2020", "3.2020.1", "3.2020\u{0}", "3/2020", "1.9999", String(repeating: "1", count: 10000)] {
    expect(LunelleRegistrationMonth.display(value, asOf: now), nil)
}

func show(_ data: PeerInfoScreenData?, opened: Bool = true, actor: Int = 303) -> String? {
    return lunelleVisibleRegistrationMonth(data: data, accountPeerId: StubId(actor), isOpenedFromChat: opened)
}
var original = PeerInfoScreenData()
original.cachedData = CachedUserData(PeerStatusSettings(.canBlock, "3.2020"))
expect(show(original), "03.2020")
expect(show(original, actor: 101), nil)
expect(show(original, opened: false), nil)
expect(show(nil), nil)
func changed(_ f: (inout PeerInfoScreenData) -> Void) -> String? {
    var copy = original; f(&copy); return show(copy)
}
expect(changed { $0.isContact = true }, nil)
for peer: EnginePeer? in [.secretChat, .group, .channel, nil] {
    expect(changed { $0.peer = peer }, nil)
    expect(changed { $0.chatPeer = peer }, nil)
}
expect(changed { $0.chatPeer = .user(TelegramUser(102)) }, nil)
expect(changed { $0.peer = .user(TelegramUser(101, excluded: true)) }, nil)
for special in [-1, -2] {
    expect(changed { $0.peer = .user(TelegramUser(special)); $0.chatPeer = $0.peer }, nil)
}
expect(changed { $0.cachedData = nil }, nil)
expect(changed { $0.cachedData = 42 }, nil)
expect(changed { $0.cachedData = CachedUserData(nil) }, nil)
let active = PeerStatusSettings(.canReport, "4.2019")
expect(changed { $0.cachedData = CachedUserData(active, botInfo: true) }, nil)
expect(changed { $0.cachedData = CachedUserData(active, botManagerId: StubId(9)) }, nil)
for bits in 0..<16 {
    for raw: String? in [nil, "", "??", "4.2019"] {
        expect(changed { $0.cachedData = CachedUserData(PeerStatusSettings(FixtureFlags(rawValue: bits), raw)) },
               bits & 7 != 0 && raw == "4.2019" ? "04.2019" : nil)
    }
}
print("PASS: \(checks) synthetic assertions (month parser and production profile gate)")
