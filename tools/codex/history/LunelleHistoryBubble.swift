// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit
import ImageIO
import TelegramCore

/// These bubbles belong to a local timeline. They have no Telegram message
/// actions, delivery checks, reactions, or network-backed image requests.
public final class LunelleHistoryBubbleView: UIView {
    private let bubble = UIView()
    public var onOpen: (() -> Void)? {
        didSet { self.bubble.isUserInteractionEnabled = self.onOpen != nil }
    }
    fileprivate var openFromTable: (() -> Void)?
    @objc private func open() { self.onOpen?() }
    public override func accessibilityActivate() -> Bool {
        guard let onOpen = self.onOpen ?? self.openFromTable else { return super.accessibilityActivate() }
        onOpen()
        return true
    }
    private let header = UILabel()
    private let body = UILabel()
    private let thumbnail = UIImageView()
    private let media = UILabel()
    private let mediaIcon = UIImageView()
    private let attachment = UIStackView()
    private let time = UILabel()
    private let trash = UIImageView(image: UIImage(systemName: "trash"))
    private var side: NSLayoutConstraint?
    private var represented: UUID?
    private static let thumbnails = DispatchQueue(label: "app.lunelle.codex.thumbnails", qos: .userInitiated)
    private var preview: DispatchWorkItem?

    public override init(frame: CGRect) {
        super.init(frame: frame)
        self.isAccessibilityElement = true
        self.bubble.layer.cornerRadius = 20
        self.bubble.layer.cornerCurve = .continuous
        self.bubble.translatesAutoresizingMaskIntoConstraints = false
        self.addSubview(self.bubble)
        self.bubble.isUserInteractionEnabled = false
        self.bubble.addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(open)))

        self.header.font = .preferredFont(forTextStyle: .subheadline)
        self.header.numberOfLines = 2
        self.body.font = .preferredFont(forTextStyle: .body)
        self.body.numberOfLines = 0
        self.media.font = .preferredFont(forTextStyle: .subheadline)
        self.media.numberOfLines = 0
        self.time.font = .preferredFont(forTextStyle: .caption1)
        self.time.numberOfLines = 2
        self.time.textColor = UIColor.label.withAlphaComponent(0.9)
        self.trash.tintColor = self.time.textColor
        self.trash.preferredSymbolConfiguration = .init(textStyle: .footnote, scale: .medium)
        self.trash.setContentHuggingPriority(.required, for: .horizontal)
        self.mediaIcon.preferredSymbolConfiguration = .init(textStyle: .title3)
        self.mediaIcon.setContentHuggingPriority(.required, for: .horizontal)
        self.attachment.addArrangedSubview(self.mediaIcon)
        self.attachment.addArrangedSubview(self.media)
        self.attachment.spacing = 9
        self.attachment.alignment = .center
        for label in [self.time, self.media, self.header, self.body] {
            label.adjustsFontForContentSizeCategory = true
        }
        self.thumbnail.layer.cornerRadius = 12
        self.thumbnail.clipsToBounds = true
        self.thumbnail.contentMode = .scaleAspectFit
        self.thumbnail.backgroundColor = .tertiarySystemFill
        let height = self.thumbnail.heightAnchor.constraint(equalToConstant: 148)
        height.priority = .defaultHigh
        height.isActive = true

        let footer = UIStackView(arrangedSubviews: [UIView(), self.trash, self.time])
        footer.spacing = 4
        footer.alignment = .center
        let stack = UIStackView(arrangedSubviews: [self.header, self.thumbnail, self.attachment, self.body, footer])
        stack.axis = .vertical
        stack.spacing = 6
        stack.translatesAutoresizingMaskIntoConstraints = false
        self.bubble.addSubview(stack)
        let width = self.bubble.widthAnchor.constraint(lessThanOrEqualTo: self.widthAnchor, multiplier: 0.9)
        width.priority = .required
        let floor = self.bubble.widthAnchor.constraint(greaterThanOrEqualToConstant: 190)
        floor.priority = .defaultHigh
        NSLayoutConstraint.activate([
            self.bubble.topAnchor.constraint(equalTo: self.topAnchor, constant: 5),
            self.bubble.bottomAnchor.constraint(equalTo: self.bottomAnchor, constant: -5),
            width, floor,
            stack.leadingAnchor.constraint(equalTo: self.bubble.leadingAnchor, constant: 14),
            stack.trailingAnchor.constraint(equalTo: self.bubble.trailingAnchor, constant: -14),
            stack.topAnchor.constraint(equalTo: self.bubble.topAnchor, constant: 11),
            stack.bottomAnchor.constraint(equalTo: self.bubble.bottomAnchor, constant: -10)
        ])
    }

    public required init?(coder: NSCoder) { return nil }

    // Blend into an opaque system surface before fading the card. A custom
    // Telegram wallpaper can have the opposite brightness to the chat theme.
    private func accented(_ base: UIColor, amount: CGFloat) -> UIColor {
        let accent: UIColor = self.tintColor
        return UIColor { traits in
            let background = base.resolvedColor(with: traits)
            guard traits.accessibilityContrast != .high else { return background }
            let tint = accent.resolvedColor(with: traits)
            var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0
            var tr: CGFloat = 0, tg: CGFloat = 0, tb: CGFloat = 0
            guard background.getRed(&r, green: &g, blue: &b, alpha: nil),
                  tint.getRed(&tr, green: &tg, blue: &tb, alpha: nil) else { return background }
            return UIColor(red: r + (tr - r) * amount, green: g + (tg - g) * amount,
                           blue: b + (tb - b) * amount, alpha: 1)
        }
    }

    func reset() {
        self.preview?.cancel()
        self.represented = nil
        self.thumbnail.image = nil
        self.openFromTable = nil
    }

    public func configure(_ item: LunelleDeletedMessage, url: URL?, russian: Bool, showChat: Bool, inline: Bool = false, font: UIFont? = nil) {
        func tr(_ ru: String, _ en: String) -> String { russian ? ru : en }
        self.represented = item.id
        self.preview?.cancel()
        self.side?.isActive = false
        self.side = item.incoming
            ? self.bubble.leadingAnchor.constraint(equalTo: self.leadingAnchor)
            : self.bubble.trailingAnchor.constraint(equalTo: self.trailingAnchor)
        self.side?.isActive = true
        let surface = UIColor.secondarySystemGroupedBackground
        self.bubble.backgroundColor = item.incoming ? surface : self.accented(surface, amount: 0.12)
        self.bubble.alpha = UIAccessibility.isDarkerSystemColorsEnabled || UIAccessibility.isReduceTransparencyEnabled ? 1.0 : 0.76
        let accent = self.accented(.label, amount: 0.28)
        let author = item.incoming ? item.author : tr("Вы", "You")
        let chat = item.chat.isEmpty ? tr("Чат", "Chat") : item.chat
        var titles: [String] = []
        if showChat { titles.append(chat) }
        if !author.isEmpty && !titles.contains(author) { titles.append(author) }
        self.header.text = titles.joined(separator: " · ")
        self.header.isHidden = titles.isEmpty
        self.header.textColor = accent
        self.body.font = font ?? .preferredFont(forTextStyle: .body)
        self.body.numberOfLines = inline ? 8 : 0
        self.body.text = item.text
        self.body.isHidden = item.text.isEmpty
        let shownDate = inline ? Date(timeIntervalSince1970: TimeInterval(item.sent)) : item.removed
        self.time.text = DateFormatter.localizedString(from: shownDate, dateStyle: inline ? .none : .short, timeStyle: .short)
        let title: String
        let symbol: String
        switch item.kind {
        case .photo: title = tr("Фото", "Photo"); symbol = "photo"
        case .voice: title = tr("Голосовое сообщение", "Voice message"); symbol = "waveform"
        case .video: title = tr("Видео", "Video"); symbol = "play.circle.fill"
        case .roundVideo: title = tr("Видеосообщение", "Video message"); symbol = "video.circle"
        case .file: title = tr("Документ", "Document"); symbol = "doc"
        case .audio: title = tr("Аудио", "Audio"); symbol = "music.note"
        case .text: title = ""; symbol = "text.alignleft"
        }
        let available = url != nil
        let size = ByteCountFormatter.string(fromByteCount: Int64(item.bytes), countStyle: .file)
        self.media.text = title + " · " + (available ? size : tr("нет локального файла", "no local file"))
        self.attachment.isHidden = item.kind == .text
        self.mediaIcon.image = UIImage(systemName: symbol)
        self.mediaIcon.tintColor = available ? accent : self.time.textColor
        self.media.textColor = available ? accent : self.time.textColor
        self.thumbnail.image = nil
        self.thumbnail.isHidden = true
        self.accessibilityTraits = inline || available ? .button : .staticText
        self.accessibilityLabel = [self.header.text, self.body.text, self.attachment.isHidden ? nil : self.media.text,
            tr("Удалено", "Deleted"), self.time.text].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: ", ")
        if let url, item.kind == .photo {
            self.thumbnail.isHidden = false
            let work = DispatchWorkItem { [weak self] in
                let options: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                    kCGImageSourceCreateThumbnailWithTransform: true,
                    kCGImageSourceShouldCacheImmediately: true,
                    kCGImageSourceThumbnailMaxPixelSize: 700]
                guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
                      let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return }
                DispatchQueue.main.async { [weak self] in
                    guard let self, self.represented == item.id else { return }
                    self.thumbnail.image = UIImage(cgImage: image)
                }
            }
            self.preview = work
            Self.thumbnails.async(execute: work)
        }
    }
}

final class LunelleHistoryBubble: UITableViewCell {
    private let card = LunelleHistoryBubbleView(frame: .zero)

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        self.selectionStyle = .none
        self.backgroundConfiguration = .clear()
        self.isAccessibilityElement = false
        self.card.translatesAutoresizingMaskIntoConstraints = false
        self.contentView.addSubview(self.card)
        NSLayoutConstraint.activate([
            self.card.leadingAnchor.constraint(equalTo: self.contentView.leadingAnchor),
            self.card.trailingAnchor.constraint(equalTo: self.contentView.trailingAnchor),
            self.card.topAnchor.constraint(equalTo: self.contentView.topAnchor),
            self.card.bottomAnchor.constraint(equalTo: self.contentView.bottomAnchor)
        ])
    }
    required init?(coder: NSCoder) { return nil }

    override func prepareForReuse() {
        super.prepareForReuse()
        self.card.reset()
    }

    func configure(_ item: LunelleDeletedMessage, url: URL?, russian: Bool, showChat: Bool, open: @escaping (UUID) -> Void) {
        self.card.configure(item, url: url, russian: russian, showChat: showChat)
        let id = item.id
        self.card.openFromTable = url == nil ? nil : { open(id) }
    }
}
