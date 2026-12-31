import UIKit
import Display

/// Uses the same live OS-facing operations for the authenticated settings screen
/// and the clearly marked credential-free preview. No network or account inputs.
public final class LunelleAppearancePanel: UITableViewController {
    private let russian: Bool
    private let offline: Bool
    private let supported: () -> Bool
    private let currentIcon: () -> String?
    private let requestIcon: (String?, @escaping (Bool) -> Void) -> Void
    private var changing = false
    private let badge = LunelleChatBadgeView(frame: CGRect(origin: .zero, size: LunelleChatBadgeView.fittedSize))

    public init(russian: Bool, offline: Bool, supported: @escaping () -> Bool, currentIcon: @escaping () -> String?, requestIcon: @escaping (String?, @escaping (Bool) -> Void) -> Void) {
        self.russian = russian
        self.offline = offline
        self.supported = supported
        self.currentIcon = currentIcon
        self.requestIcon = requestIcon
        super.init(style: .insetGrouped)
    }
    public required init?(coder: NSCoder) { return nil }

    private func text(_ ru: String, _ en: String) -> String { russian ? ru : en }

    public override func viewDidLoad() {
        super.viewDidLoad()
        navigationItem.largeTitleDisplayMode = .never
        if offline { navigationItem.prompt = text("Автономный просмотр · вход отключён", "Offline preview · sign-in disabled") }
        refreshTitle()
        if offline {
            let item = UIBarButtonItem(title: "DEMO", style: .plain, target: self, action: #selector(openLunelleDemo))
            item.accessibilityLabel = text("Открыть демосад", "Open demo garden")
            item.accessibilityIdentifier = "lunelle.demo.open"
            navigationItem.rightBarButtonItem = item
        } else {
            navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closePanel))
        }
        NotificationCenter.default.addObserver(self, selector: #selector(refreshBadge), name: LunelleAppearance.badgeChanged, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(becameActive), name: UIApplication.didBecomeActiveNotification, object: nil)
    }
    @objc private func openLunelleDemo() {
        guard offline else { return }
        navigationController?.pushViewController(LunelleDemoController(russian: russian), animated: true)
    }
    @objc private func closePanel() { dismiss(animated: true) }
    private func refreshTitle() {
        title = text("Оформление Lunelle", "Lunelle Appearance")
        // App-owned, centered navigation item. UIKit handles safe areas, rotation
        // and modal presentation. Keep the plain title for large accessibility type.
        navigationItem.titleView = LunelleAppearance.badgeEnabled && !traitCollection.preferredContentSizeCategory.isAccessibilityCategory ? badge : nil
    }
    @objc private func refreshBadge() {
        refreshTitle()
        tableView.reloadData()
    }
    @objc private func becameActive() { refreshBadge() }
    public override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        refreshBadge()
    }
    public override func numberOfSections(in tableView: UITableView) -> Int { 2 }
    public override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        section == 0 ? LunelleAppearance.icons.count : 1
    }
    public override func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        section == 0 ? text("Иконка приложения", "App icon") : text("Заголовок чатов", "Chats header")
    }
    public override func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        if section == 0 {
            if !supported() { return text("На этом устройстве смена иконки недоступна.", "This device doesn't allow alternate icons.") }
            if offline { return text("Автономный просмотр без аккаунта. Иконку на экране «Домой» меняет сама iOS. Подключение к Telegram отключено.", "Offline preview without an account. iOS changes the actual Home Screen icon. Telegram networking is disabled.") }
            return nil
        }
        return text("Плашка появится вместо обычного заголовка списка чатов, не касаясь часов и Dynamic Island. При нехватке места останется обычный заголовок.", "Uses the chat list's title area, not the clock or Dynamic Island. If space is tight, the normal title stays.")
    }
    public override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
        var content = cell.defaultContentConfiguration()
        if indexPath.section == 0 {
            let icon = LunelleAppearance.icons[indexPath.row]
            content.text = russian ? icon.russian : icon.english
            content.image = UIImage(named: icon.preview, in: Bundle.main, compatibleWith: nil)
            content.imageProperties.maximumSize = CGSize(width: 42, height: 42)
            content.imageProperties.cornerRadius = 10
            let chosen = currentIcon() == icon.id
            cell.accessoryType = chosen ? .checkmark : .none
            cell.accessibilityTraits = chosen ? [.button, .selected] : [.button]
            if !supported() || changing {
                cell.accessibilityTraits.insert(.notEnabled)
                cell.selectionStyle = .none
                content.textProperties.color = .secondaryLabel
            }
        } else {
            let label = text("Плашка Lunelle", "Lunelle badge")
            content.text = label
            cell.selectionStyle = .none
            let toggle = UISwitch()
            toggle.isOn = LunelleAppearance.badgeEnabled
            toggle.accessibilityLabel = label
            toggle.addTarget(self, action: #selector(switchBadge(_:)), for: .valueChanged)
            cell.accessoryView = toggle
        }
        cell.contentConfiguration = content
        return cell
    }
    @objc private func switchBadge(_ sender: UISwitch) {
        LunelleAppearance.setBadge(sender.isOn)
    }
    public override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        guard indexPath.section == 0, !changing, supported() else { return }
        let target = LunelleAppearance.icons[indexPath.row].id
        guard target != currentIcon() else { return }
        changing = true
        tableView.reloadData()
        requestIcon(target) { [weak self] success in
            DispatchQueue.main.async {
                guard let self else { return }
                self.changing = false
                self.tableView.reloadData() // selection reflects OS state, never an optimistic write
                if !success && self.viewIfLoaded?.window != nil {
                    let alert = UIAlertController(title: self.text("Иконка не изменена", "Icon wasn't changed"), message: self.text("iOS не применила иконку. Можно повторить попытку из этого экрана.", "iOS didn't apply the new icon. You can try again from this screen."), preferredStyle: .alert)
                    alert.addAction(UIAlertAction(title: "OK", style: .default))
                    self.present(alert, animated: true)
                }
            }
        }
    }
}
