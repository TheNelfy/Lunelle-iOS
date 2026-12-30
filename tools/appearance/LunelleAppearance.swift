import UIKit

public struct LunelleIconChoice {
    public let id: String?
    public let preview: String
    public let english: String
    public let russian: String
}

public enum LunelleAppearance {
    public static let badgeKey = "Lunelle.Appearance.ChatTitleBadge.v1"
    public static let badgeChanged = Notification.Name("Lunelle.Appearance.ChatTitleBadge.changed")
    public static var badgeEnabled: Bool { UserDefaults.standard.bool(forKey: badgeKey) }
    public static func setBadge(_ enabled: Bool) {
        guard enabled != badgeEnabled else { return }
        UserDefaults.standard.set(enabled, forKey: badgeKey)
        NotificationCenter.default.post(name: badgeChanged, object: nil)
    }
    public static let icons = [
        LunelleIconChoice(id: nil, preview: "LunelleRoastPreview", english: "Original", russian: "Основная"),
        LunelleIconChoice(id: "LunelleTerra", preview: "LunelleTerraPreview", english: "Terracotta", russian: "Терракота"),
        LunelleIconChoice(id: "LunelleInk", preview: "LunelleInkPreview", english: "Ink", russian: "Тушь"),
        LunelleIconChoice(id: "LunelleJade", preview: "LunelleJadePreview", english: "Jade", russian: "Нефрит")
    ]
}

/// Fixed, small decorative header; never attached to a status-bar or system window.
public final class LunelleChatBadgeView: UIView {
    public static let fittedSize = CGSize(width: 88, height: 23)
    private let mark = CAShapeLayer()
    private let word = UILabel()

    public override var intrinsicContentSize: CGSize { Self.fittedSize }

    public override init(frame: CGRect) {
        super.init(frame: frame)
        self.backgroundColor = UIColor(red: 0.18, green: 0.13, blue: 0.12, alpha: 1)
        self.isUserInteractionEnabled = false
        self.isAccessibilityElement = true
        self.accessibilityTraits = .header
        self.accessibilityLabel = "Lunelle"
        self.layer.cornerRadius = 11.5
        self.mark.fillRule = .evenOdd
        self.mark.fillColor = UIColor(red: 0.94, green: 0.70, blue: 0.52, alpha: 1).cgColor
        let full = UIBezierPath()
        full.move(to: CGPoint(x: 6.0, y: 0.5))
        full.addCurve(to: CGPoint(x: 14, y: 6.4), controlPoint1: CGPoint(x: 10.7, y: 0.1), controlPoint2: CGPoint(x: 14, y: 2.5))
        full.addCurve(to: CGPoint(x: 6.3, y: 12.4), controlPoint1: CGPoint(x: 14, y: 10.2), controlPoint2: CGPoint(x: 11.4, y: 12.8))
        full.addLine(to: CGPoint(x: 1.3, y: 14.5))
        full.addLine(to: CGPoint(x: 2.0, y: 10.6))
        full.addCurve(to: CGPoint(x: 6.0, y: 0.5), controlPoint1: CGPoint(x: -2.2, y: 7.7), controlPoint2: CGPoint(x: 0, y: 1.0))
        full.close()
        for x in [4.0, 8.0] { full.append(UIBezierPath(ovalIn: CGRect(x: x, y: 4.8, width: 2, height: 2))) }
        self.mark.path = full.cgPath
        self.layer.addSublayer(self.mark)
        self.word.font = UIFont.systemFont(ofSize: 13, weight: .semibold)
        self.word.textColor = UIColor(red: 0.99, green: 0.93, blue: 0.85, alpha: 1)
        self.word.text = "Lunelle"
        self.word.isAccessibilityElement = false
        self.addSubview(self.word)
    }

    public required init?(coder: NSCoder) { return nil }

    public override func layoutSubviews() {
        super.layoutSubviews()
        let natural = Self.fittedSize
        self.mark.frame = CGRect(x: (bounds.width - natural.width) / 2 + 9, y: (bounds.height - 15) / 2, width: 15, height: 15)
        self.word.frame = CGRect(x: self.mark.frame.maxX + 5, y: 0, width: 53, height: bounds.height)
    }
}
