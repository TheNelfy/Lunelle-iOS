// Local concept model. No accounts, persistence, real gifts or payments.
struct LunelleDemoState: Equatable {
    enum Field { case stars, gram }
    enum Cast: CaseIterable { case moss, comet }
    private(set) var stars: Int = 250
    private(set) var gramHundredths: Int = 750
    private(set) var cast: Cast = .moss
    private(set) var blooming = false

    mutating func choose(_ character: Cast) {
        cast = character
        blooming = false
    }

    mutating func plant() { blooming = true }
    mutating func reset() { self = LunelleDemoState() }

    // Reject instead of trimming, clamping, rounding, or accepting other syntax.
    // The limit counts actual bytes without traversing an oversized input.
    mutating func set(_ field: Field, input: String) -> Bool {
        let bytes = Array(input.utf8.prefix(10))
        guard !bytes.isEmpty, bytes.count <= 9 else { return false }
        let parts = bytes.split(maxSplits: 1, omittingEmptySubsequences: false, whereSeparator: { $0 == 46 || $0 == 44 })
        guard let whole = parts.first, (1...6).contains(whole.count),
              let w = Self.digits(whole) else { return false }
        switch field {
        case .stars:
            guard parts.count == 1 else { return false }
            stars = w
        case .gram:
            var cents = 0
            if parts.count == 2 {
                let fraction = parts[1]
                guard (1...2).contains(fraction.count), let n = Self.digits(fraction) else { return false }
                cents = fraction.count == 1 ? n * 10 : n
            }
            gramHundredths = w * 100 + cents
        }
        return true
    }

    private static func digits(_ ascii: ArraySlice<UInt8>) -> Int? {
        var result = 0
        for byte in ascii {
            guard (48...57).contains(byte) else { return nil }
            result = result * 10 + Int(byte - 48)
        }
        return result
    }

    func display(_ field: Field, russian: Bool) -> String {
        switch field {
        case .stars: return String(stars)
        case .gram:
            let f = gramHundredths % 100
            return String(gramHundredths / 100) + (russian ? "," : ".") + (f < 10 ? "0" : "") + String(f)
        }
    }
}
