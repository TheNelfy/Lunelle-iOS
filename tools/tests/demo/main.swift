private var count = 0
private func check(_ condition: @autoclosure () -> Bool, _ info: String = #function, line: Int = #line) {
    precondition(condition(), "Failed on line \(line): \(info)")
    count += 1
}
var s = LunelleDemoState()
let initial = s
check(s.stars == 250 && s.gramHundredths == 750 && !s.blooming && s.cast == .moss)
for g in ["", "-1", "+1", ".5", "0.", "0,,", "0,0.2", "1.000", "1,", "1e2", "1 000", "NaN", "1\n", "１２", "٩", "0\u{0}", "1000000", "999999.999", "123_456", "0.01x", String(repeating: "1", count: 100_000)] {
    let before = s
    check(!s.set(.gram, input:g) && s == before, g)
}
for bad in ["0,1", "3.00", "1000000", "9999999", "-0", " 13", "1e1", "9٠", String(repeating:"9", count:100_000)] {
    let before = s
    check(!s.set(.stars, input:bad) && s == before)
}
for n in stride(from:0, through:999_999, by:997) {
    check(s.set(.stars, input:String(n)) && s.stars == n && s.display(.stars,russian:true) == String(n))
}
check(s.set(.stars,input:"999999") && s.stars == 999_999)
check(s.set(.stars,input:"000003") && s.stars == 3)
for whole in [0,1,25,90,10980,999999] {
    for cents in 0..<100 {
        let f = (cents < 10 ? "0" : "") + String(cents)
        for ru in [true,false] {
            let input = "\(whole)" + (ru ? "," : ".") + f
            check(s.set(.gram,input:input) && s.gramHundredths == whole*100+cents && s.display(.gram,russian:ru) == input)
        }
    }
}
check(s.set(.gram,input:"0,1") && s.gramHundredths == 10)
check(s.set(.gram,input:"000043") && s.gramHundredths == 4300)
let oldStars = s.stars, oldGram = s.gramHundredths
for actor in LunelleDemoState.Cast.allCases {
    s.choose(actor)
    check(!s.blooming && s.cast == actor)
    s.plant()
    check(s.blooming && s.stars == oldStars && s.gramHundredths == oldGram)
    let after = s
    s.plant()
    check(s == after)
}
s.reset()
check(s == initial)
print("passed \(count) Swift model checks")
