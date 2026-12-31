import Foundation

@main
struct MetadataTests {
    static func main() {
        let convert = LunelleMetadataCore.dialogID
        assert(convert(42,.user) == "42")
        assert(convert(42,.group) == "-42")
        assert(convert(42,.channel) == "-1000000000042")
        assert(convert(1_099_511_627_775,.user) == "1099511627775")
        assert(convert(999_999_999_999,.group) == "-999999999999")
        assert(convert(997_852_516_352,.channel) == "-1997852516352")
        assert(convert(1_002_147_483_649,.monoforum) == "-2002147483649")
        assert(convert(3_000_000_000_000,.monoforum) == "-4000000000000")
        assert(convert(1_099_511_627_776,.user) == nil)
        assert(convert(1_000_000_000_000,.group) == nil)
        assert(convert(997_852_516_353,.channel) == nil)
        assert(convert(1_002_147_483_648,.monoforum) == nil)
        assert(convert(3_000_000_000_001,.monoforum) == nil)
        for x in [Int64.min,-1,0,Int64.max] as [Int64] {
            for kind in [LunelleMetadataCore.Kind.user,.group,.channel,.monoforum] {
                assert(convert(x,kind) == nil)
            }
        }
        for value in 1...10_000 {
            let raw = Int64(value)
            let user = convert(raw,.user)!
            let group = convert(raw,.group)!
            let channel = convert(raw,.channel)!
            let mono = convert(raw + 1_002_147_483_648,.monoforum)!
            assert(Set([user,group,channel,mono]).count == 4)
            assert(Int64(channel) == -(1_000_000_000_000 + raw))
            assert(Int64(user) == raw && Int64(group) == -raw)
        }
        for value in [nil,Int.min,-1,0,Int.max] as [Int?] { assert(LunelleMetadataCore.dc(value) == nil) }
        assert(LunelleMetadataCore.dc(1) == "1")
        assert(LunelleMetadataCore.dc(5) == "5")
        assert(LunelleMetadataCore.dc(Int(Int32.max)) == String(Int32.max))
        print("Metadata numeric conversion and DC bounds: 10,000 namespace samples plus boundaries passed.")
    }
}
