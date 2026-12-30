import Foundation

// Run with swiftc <LunelleAppearanceSnapshot.swift> <this file> -o /tmp/lunelle-backup-test.
func check(_ value: @autoclosure () -> Bool, _ message: String) {
    if !value() { fatalError(message) }
}
var count = 0
for i: Int32 in 0 ... 6 {
    for j: Int32 in 0 ... 6 {
        for system in [false, true] {
            for serif in [false, true] {
                for badge in [false, true] {
                    guard let prefs = LunelleAppearanceSnapshot(systemSize: system, chatSize: i, listSize: j, serif: serif, badge: badge) else {
                        fatalError("Rejected a supported setting")
                    }
                    check(prefs.encoded.count == 10, "Excess payload capacity")
                    check(LunelleAppearanceSnapshot(data: prefs.encoded) == prefs, "Lost a setting")
                    count += 1
                }
            }
        }
    }
}
let good = [UInt8]([76, 85, 78, 69, 1, 0, 2, 6, 1, 0])
let valid: [Set<UInt8>] = [Set([UInt8(76)]), Set([85]), Set([78]), Set([69]), Set([1]), Set([0, 1]), Set(0 ... 6), Set(0 ... 6), Set([0, 1]), Set([0, 1])]
for index in good.indices {
    for b in UInt8.min ... UInt8.max {
        var edited = good
        edited[index] = b
        check((LunelleAppearanceSnapshot(data: Data(edited)) != nil) == valid[index].contains(b), "Accepted a bad field")
        count += 1
    }
}
for n in 0 ... 9 {
    check(LunelleAppearanceSnapshot(data: Data(good.prefix(n))) == nil, "Accepted truncation")
    count += 1
}
for byte in UInt8.min ... UInt8.max {
    check(LunelleAppearanceSnapshot(data: Data(good + [byte])) == nil, "Accepted trailing byte")
    count += 1
}
for bad in [Int32.min, -1, 7, 99, Int32.max] {
    check(LunelleAppearanceSnapshot(systemSize: true, chatSize: bad, listSize: 0, serif: false, badge: false) == nil, "Accepted unknown chat size")
    check(LunelleAppearanceSnapshot(systemSize: true, chatSize: 0, listSize: bad, serif: false, badge: false) == nil, "Accepted unknown list size")
    count += 2
}
print("Passed \(count) backup schema cases")
