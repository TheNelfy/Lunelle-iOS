import Foundation

/// Private, fixed-size format: magic, schema, system size, chat size,
/// list size, serif typeface, badge. There is no string or opaque data field.
struct LunelleAppearanceSnapshot: Equatable {
    let systemSize: Bool
    let chatSize: UInt8
    let listSize: UInt8
    let serif: Bool
    let badge: Bool

    init?(systemSize: Bool, chatSize: Int32, listSize: Int32, serif: Bool, badge: Bool) {
        guard (0 ... 6).contains(chatSize), (0 ... 6).contains(listSize) else { return nil }
        self.systemSize = systemSize
        self.chatSize = UInt8(chatSize)
        self.listSize = UInt8(listSize)
        self.serif = serif
        self.badge = badge
    }

    var encoded: Data {
        return Data([0x4c, 0x55, 0x4e, 0x45, 1, systemSize ? 1 : 0, chatSize, listSize, serif ? 1 : 0, badge ? 1 : 0])
    }

    init?(data: Data) {
        guard data.count == 10 else { return nil }
        let bytes = [UInt8](data)
        guard bytes[0 ... 4].elementsEqual([0x4c, 0x55, 0x4e, 0x45, 1]),
              bytes[5] < 2, bytes[8] < 2, bytes[9] < 2 else { return nil }
        self.init(systemSize: bytes[5] == 1, chatSize: Int32(bytes[6]), listSize: Int32(bytes[7]), serif: bytes[8] == 1, badge: bytes[9] == 1)
    }
}
