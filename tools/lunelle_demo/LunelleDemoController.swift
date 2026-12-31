import UIKit

/// This controller takes only a language flag. It never accepts a chat, a recipient
/// identifier, a wallet, a message, or any app/account context.
public final class LunelleDemoController: UIViewController, UITextFieldDelegate {
    private let russian: Bool
    private var openedModally = false
    private var state = LunelleDemoState()
    private let art = LunelleGardenPrint()
    private let scroll = UIScrollView()
    private let content = UIStackView()
    private let castButton = UIButton(type: .system)
    private let plantButton = UIButton(type: .system)
    private let heading = UILabel()
    private let caption = UILabel()
    private let errorLabel = UILabel()
    private let starsField = UITextField()
    private let gramField = UITextField()

    public init(russian: Bool) {
        self.russian = russian
        super.init(nibName: nil, bundle: nil)
    }
    public static func modal(russian: Bool) -> UINavigationController {
        let garden = LunelleDemoController(russian: russian)
        garden.openedModally = true
        return UINavigationController(rootViewController: garden)
    }

    public required init?(coder: NSCoder) { return nil }

    private func tr(_ ru: String, _ en: String) -> String { russian ? ru : en }
    private func label(_ text: String, _ style: UIFont.TextStyle, _ secondary: Bool = false) -> UILabel {
        let v = UILabel()
        configure(v, text, style, secondary)
        return v
    }
    private func configure(_ v: UILabel, _ text: String, _ style: UIFont.TextStyle, _ secondary: Bool = false) {
        v.numberOfLines = 0
        v.text = text
        v.font = .preferredFont(forTextStyle: style)
        v.adjustsFontForContentSizeCategory = true
        v.textColor = secondary ? .secondaryLabel : .label
    }
    private var accent: UIColor {
        UIColor { $0.userInterfaceStyle == .dark ?
            UIColor(red: 0.96, green: 0.76, blue: 0.62, alpha: 1) :
            UIColor(red: 0.43, green: 0.24, blue: 0.15, alpha: 1) }
    }
    private var printBack: UIColor { UIColor(red: 0.14, green: 0.17, blue: 0.15, alpha: 1) }

    public override func viewDidLoad() {
        super.viewDidLoad()
        title = tr("Лунный сад", "Moon Garden")
        navigationItem.largeTitleDisplayMode = .never
        view.backgroundColor = .systemGroupedBackground
        if openedModally {
            navigationItem.leftBarButtonItem = UIBarButtonItem(barButtonSystemItem: .close, target: self, action: #selector(close))
        }
        let banner = label(tr("DEMO  ·  ВЫМЫШЛЕННАЯ СЦЕНА", "DEMO  ·  FICTIONAL SCENE"), .footnote)
        banner.textAlignment = .center
        banner.backgroundColor = printBack
        banner.textColor = .white
        banner.accessibilityIdentifier = "lunelle.demo.banner"
        banner.accessibilityTraits.insert(.header)
        banner.translatesAutoresizingMaskIntoConstraints = false
        scroll.translatesAutoresizingMaskIntoConstraints = false
        scroll.keyboardDismissMode = .interactive
        scroll.alwaysBounceVertical = true
        content.axis = .vertical
        content.spacing = 12
        content.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(banner)
        view.addSubview(scroll)
        scroll.addSubview(content)
        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            banner.topAnchor.constraint(equalTo: safe.topAnchor),
            banner.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            banner.trailingAnchor.constraint(equalTo: safe.trailingAnchor),
            banner.heightAnchor.constraint(greaterThanOrEqualToConstant: 34),
            scroll.topAnchor.constraint(equalTo: banner.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: safe.trailingAnchor),
            content.topAnchor.constraint(equalTo: scroll.contentLayoutGuide.topAnchor, constant: 18),
            content.bottomAnchor.constraint(equalTo: scroll.contentLayoutGuide.bottomAnchor, constant: -24),
            content.leadingAnchor.constraint(equalTo: scroll.contentLayoutGuide.leadingAnchor, constant: 18),
            content.trailingAnchor.constraint(equalTo: scroll.contentLayoutGuide.trailingAnchor, constant: -18),
            content.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -36)
        ])
        if #available(iOS 15.0, *) {
            scroll.bottomAnchor.constraint(equalTo: view.keyboardLayoutGuide.topAnchor).isActive = true
        } else {
            scroll.bottomAnchor.constraint(equalTo: safe.bottomAnchor).isActive = true
        }
        let intro = label(tr("Виртуальная оранжерея Lunelle. Здесь нет настоящих чатов, NFT или переводов.", "Lunelle’s imaginary greenhouse. No real chats, NFTs or transfers."), .subheadline, true)
        content.addArrangedSubview(intro)
        let card = UIStackView()
        card.axis = .vertical
        card.spacing = 7
        card.isLayoutMarginsRelativeArrangement = true
        card.directionalLayoutMargins = NSDirectionalEdgeInsets(top: 14, leading: 14, bottom: 14, trailing: 14)
        card.backgroundColor = .secondarySystemGroupedBackground
        card.layer.cornerRadius = 19
        art.layer.cornerRadius = 13
        art.clipsToBounds = true
        art.accessibilityIdentifier = "lunelle.demo.art"
        art.isAccessibilityElement = true
        art.accessibilityTraits = .image
        art.heightAnchor.constraint(equalToConstant: 150).isActive = true
        configure(heading, "", .title2)
        heading.accessibilityTraits.insert(.header)
        configure(caption, "", .body, true)
        caption.accessibilityIdentifier = "lunelle.demo.scene"
        [art, heading, caption].forEach { card.addArrangedSubview($0) }
        content.addArrangedSubview(card)
        setupButton(castButton, id: "cast", action: #selector(cycleCast))
        setupButton(plantButton, id: "plant", action: #selector(plant), primary: true)
        content.addArrangedSubview(castButton)
        content.addArrangedSubview(plantButton)
        let balances = label(tr("DEMO  /  Воображаемый баланс", "DEMO  /  Imaginary balance"), .headline)
        balances.accessibilityTraits.insert(.header)
        content.addArrangedSubview(balances)
        addField(starsField, name: "Stars", id: "stars", decimal: false)
        addField(gramField, name: "GRAM", id: "gram", decimal: true)
        configure(errorLabel, "", .footnote)
        errorLabel.isHidden = true
        content.addArrangedSubview(errorLabel)
        content.addArrangedSubview(label(tr("Stars: 0–999 999. GRAM: до 999 999,99. Числа видны только здесь; после закрытия макета всё сбросится.", "Stars: 0–999,999. GRAM: up to 999,999.99. These figures exist only here and reset when you close the study."), .footnote, true))
        let reset = UIButton(type: .system)
        setupButton(reset, id: "reset", action: #selector(resetAll))
        reset.setTitle(tr("Сбросить макет", "Reset study"), for: .normal)
        content.addArrangedSubview(reset)
        renderScene()
        renderFields()
    }

    private func setupButton(_ b: UIButton, id: String, action: Selector, primary: Bool = false) {
        b.accessibilityIdentifier = "lunelle.demo." + id
        b.titleLabel?.font = .preferredFont(forTextStyle: .headline)
        b.titleLabel?.adjustsFontForContentSizeCategory = true
        b.titleLabel?.numberOfLines = 0
        b.titleLabel?.textAlignment = .center
        b.titleLabel?.lineBreakMode = .byWordWrapping
        b.heightAnchor.constraint(greaterThanOrEqualToConstant: 48).isActive = true
        b.setTitleColor(primary ? .white : accent, for: .normal)
        b.backgroundColor = primary ? printBack : .secondarySystemGroupedBackground
        b.layer.cornerRadius = 12
        b.addTarget(self, action: action, for: .touchUpInside)
    }
    private func addField(_ field: UITextField, name: String, id: String, decimal: Bool) {
        let row = UIStackView()
        row.axis = .vertical
        row.spacing = 2
        row.isLayoutMarginsRelativeArrangement = true
        row.directionalLayoutMargins = NSDirectionalEdgeInsets(top: 8, leading: 14, bottom: 6, trailing: 14)
        row.backgroundColor = .secondarySystemGroupedBackground
        row.layer.cornerRadius = 12
        let key = "DEMO  /  " + name
        row.addArrangedSubview(label(key, .caption1, true))
        field.font = .preferredFont(forTextStyle: .body)
        field.adjustsFontForContentSizeCategory = true
        field.accessibilityLabel = tr("Вымышленный баланс ", "Imaginary balance ") + name
        field.accessibilityIdentifier = "lunelle.demo." + id
        field.keyboardType = decimal ? .decimalPad : .numberPad
        field.autocorrectionType = .no
        field.spellCheckingType = .no
        field.delegate = self
        field.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true
        let tools = UIToolbar()
        let spacer = UIBarButtonItem(barButtonSystemItem: .flexibleSpace, target: nil, action: nil)
        let done = UIBarButtonItem(title: tr("Готово", "Done"), style: .plain, target: self, action: #selector(applyFields))
        tools.items = [spacer, done]
        tools.sizeToFit()
        field.inputAccessoryView = tools
        row.addArrangedSubview(field)
        content.addArrangedSubview(row)
    }
    public func textFieldDidBeginEditing(_ textField: UITextField) {
        DispatchQueue.main.async { [weak self, weak textField] in
            guard let self, let textField, textField.isFirstResponder else { return }
            self.scroll.scrollRectToVisible(textField.convert(textField.bounds.insetBy(dx: 0, dy: -12), to: self.scroll), animated: !UIAccessibility.isReduceMotionEnabled)
        }
    }
    public func textField(_ textField: UITextField, shouldChangeCharactersIn range: NSRange, replacementString string: String) -> Bool {
        guard string.utf8.prefix(10).count < 10, let text = textField.text, let r = Range(range, in: text) else { return false }
        let proposed = text.replacingCharacters(in: r, with: string)
        return proposed.utf8.count <= (textField === starsField ? 6 : 9)
    }
    public func textFieldShouldReturn(_ textField: UITextField) -> Bool { applyFields(); return true }

    private func renderFields() {
        starsField.text = state.display(.stars, russian: russian)
        gramField.text = state.display(.gram, russian: russian)
        errorLabel.isHidden = true
    }
    private func commit() -> Bool {
        var next = state
        let starsOK = next.set(.stars, input: starsField.text ?? "")
        let gramOK = next.set(.gram, input: gramField.text ?? "")
        guard starsOK && gramOK else {
            let msg = !starsOK ?
                tr("DEMO · Введите целое число Stars от 0 до 999 999.", "DEMO · Enter a whole Stars figure from 0 to 999,999.") :
                tr("DEMO · GRAM: введите число от 0 до 999 999,99 с одной или двумя цифрами после запятой либо целое.", "DEMO · GRAM: enter 0 to 999,999.99 with up to two fractional digits.")
            errorLabel.text = msg
            errorLabel.isHidden = false
            let invalid = starsOK ? gramField : starsField
            invalid.becomeFirstResponder()
            UIAccessibility.post(notification: .announcement, argument: msg)
            return false
        }
        state = next
        renderFields()
        view.endEditing(true)
        return true
    }
    @objc private func applyFields() { _ = commit() }
    @objc private func close() { dismiss(animated: true) }
    @objc private func cycleCast() {
        guard commit() else { return }
        state.choose(state.cast == .moss ? .comet : .moss)
        renderScene()
        UIAccessibility.post(notification: .announcement, argument: caption.text)
    }
    @objc private func plant() {
        guard commit() else { return }
        state.plant()
        renderScene()
        scroll.scrollRectToVisible(art.convert(art.bounds, to: scroll), animated: false)
        if !UIAccessibility.isReduceMotionEnabled {
            art.layer.removeAllAnimations()
            art.transform = CGAffineTransform(scaleX: 0.96, y: 0.96)
            UIView.animate(withDuration: 0.52, delay: 0, usingSpringWithDamping: 0.72, initialSpringVelocity: 0, options: [.allowUserInteraction, .beginFromCurrentState], animations: { self.art.transform = .identity })
        }
        UIAccessibility.post(notification: .announcement, argument: caption.text)
    }
    @objc private func resetAll() {
        view.endEditing(true)
        state.reset()
        art.layer.removeAllAnimations()
        art.transform = .identity
        renderScene()
        renderFields()
        scroll.setContentOffset(CGPoint(x: 0, y: -scroll.adjustedContentInset.top), animated: false)
        UIAccessibility.post(notification: .announcement, argument: tr("Демомакет сброшен", "Demo study reset"))
    }
    private func renderScene() {
        let first = state.cast == .moss
        let actor = first ? tr("Мох", "Moss") : tr("Комета", "Comet")
        let gift = first ? tr("Лунный бутон", "Lunar bud") : tr("Орбитальный цветок", "Orbit bloom")
        heading.text = "DEMO  /  " + gift
        caption.text = "DEMO · " + (state.blooming ? tr("Для персонажа «", "For fictional character ") + actor + tr("» распустился цветок. Ничего не отправлено.", ": the flower opened. Nothing was sent.") : tr("Персонаж «", "Fictional character ") + actor + tr("» ждёт, когда раскроется бутон.", " is waiting for the bud to open."))
        castButton.setTitle(tr("Сменить персонажа: ", "Change character: ") + actor, for: .normal)
        plantButton.setTitle(state.blooming ? tr("Повторить анимацию", "Replay animation") : tr("Раскрыть демоподарок", "Open demo gift"), for: .normal)
        art.blooming = state.blooming
        art.comet = !first
        art.accessibilityLabel = "DEMO · " + gift
        art.setNeedsDisplay()
    }
}

// The mark is printed into the artwork, not a removable overlay or share option.
private final class LunelleGardenPrint: UIView {
    var blooming = false
    var comet = false

    override func draw(_ rect: CGRect) {
        guard let c = UIGraphicsGetCurrentContext() else { return }
        let w = bounds.width, h = bounds.height
        guard w > 0, h > 0 else { return }
        let cream = UIColor(red: 0.99, green: 0.90, blue: 0.73, alpha: 1)
        let brass = UIColor(red: 0.83, green: 0.64, blue: 0.43, alpha: 1)
        let mint = UIColor(red: 0.64, green: 0.80, blue: 0.68, alpha: 1)
        let ground = UIColor(red: 0.14, green: 0.17, blue: 0.15, alpha: 1)
        ground.setFill()
        c.fill(bounds)
        c.saveGState()
        let scale = min(w / 244, h / 132)
        c.translateBy(x: w * 0.5, y: h * 0.5 - 2)
        c.scaleBy(x: scale, y: scale)
        c.setLineWidth(0.65)
        c.setStrokeColor(brass.withAlphaComponent(0.58).cgColor)
        for radius: CGFloat in [45, 54] {
            c.strokeEllipse(in: CGRect(x: -radius, y: -radius, width: radius * 2, height: radius * 2))
        }
        // Tiny uneven stars around the illustrated specimen, not NFT/coin artwork.
        for (x,y) in [(-86,-30),(-73,11),(66,-34),(79,19),(-90,33),(96,-8)] {
            let p = CGPoint(x: x, y: y)
            c.setFillColor(cream.cgColor)
            c.fillEllipse(in: CGRect(x: p.x, y: p.y, width: 2, height: 2))
        }
        let n = comet ? 7 : 5
        for i in 0..<n {
            c.saveGState()
            c.rotate(by: CGFloat(i) * 2 * .pi / CGFloat(n) + (comet ? .pi / 10 : 0))
            let radius: CGFloat = blooming ? 38 : 23
            let petal = UIBezierPath()
            petal.move(to: .zero)
            petal.addQuadCurve(to: CGPoint(x: 0, y: -radius), controlPoint: CGPoint(x: -18, y: -radius * 0.64))
            petal.addQuadCurve(to: .zero, controlPoint: CGPoint(x: 13, y: -radius * 0.82))
            (i.isMultiple(of: 2) ? (comet ? brass : mint) : cream).setFill()
            petal.fill()
            c.restoreGState()
        }
        c.setFillColor(brass.cgColor)
        c.fillEllipse(in: CGRect(x: -6, y: -6, width: 12, height: 12))
        c.restoreGState()
        let inf: [NSAttributedString.Key: Any] = [.font: UIFont.monospacedSystemFont(ofSize: 10, weight: .semibold), .foregroundColor: cream]
        (("L / 0" + (comet ? "2" : "1")) as NSString).draw(at: CGPoint(x: 12, y: 10), withAttributes: inf)
        ("D E M O" as NSString).draw(at: CGPoint(x: max(8,w - 64), y: h - 24), withAttributes: inf)
        // The large, branded centre band travels with the picture and clearly
        // distinguishes even a crop of the artifact from a tradeable gift.
        let mark: NSString = "D E M O"
        let type: [NSAttributedString.Key: Any] = [.font: UIFont.monospacedSystemFont(ofSize: 10, weight: .heavy), .foregroundColor: cream]
        let measure = mark.size(withAttributes: type)
        let band = CGRect(x: (w - measure.width) / 2 - 7, y: h * 0.5 - 1, width: measure.width + 14, height: measure.height + 4)
        ground.setFill()
        UIBezierPath(roundedRect: band, cornerRadius: 2).fill()
        mark.draw(at: CGPoint(x: band.minX + 7, y: band.minY + 2), withAttributes: type)
    }
}
