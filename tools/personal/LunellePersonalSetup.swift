import UIKit
import BuildConfig
import LocalAuthentication

@objc(LunellePersonalSetupDelegate)
final class LunellePersonalSetupDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: "Default Configuration", sessionRole: session.role)
        if session.role == .windowApplication { config.delegateClass = SceneDelegate.self }
        return config
    }
}

// UIKit may remember the v2/v3 preview's scene name across an in-place update.
@objc(LunelleOfflineSceneDelegate) final class LunellePreviousPreviewScene: SceneDelegate {}

final class LunellePersonalSetup: UITableViewController {
    private let idField = UITextField()
    private let hashField = UITextField()
    private let status = UILabel()
    private let save = UIButton(type: .system)
    private var firstState: Int = 2
    private var saved = false
    private var authenticating = false
    private var backgroundGeneration = 0

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Личная настройка Lunelle"
        tableView.keyboardDismissMode = .interactive
        idField.placeholder = "API ID приложения (число)"
        hashField.placeholder = "API hash приложения"
        for field in [idField, hashField] {
            field.isSecureTextEntry = true
            field.autocapitalizationType = .none
            field.autocorrectionType = .no
            field.spellCheckingType = .no
            field.borderStyle = .roundedRect
            field.font = .preferredFont(forTextStyle: .body)
            field.adjustsFontForContentSizeCategory = true
        }
        idField.keyboardType = .numberPad
        hashField.keyboardType = .asciiCapable
        status.font = .preferredFont(forTextStyle: .body)
        status.adjustsFontForContentSizeCategory = true
        status.numberOfLines = 0
        firstState = BuildConfig.lunelleLaunchState()
        save.setTitle(firstState == 4 ? "Подтвердить замену на iPhone" : "Сохранить на этом iPhone", for: .normal)
        save.addTarget(self, action: #selector(savePair), for: .touchUpInside)
        switch firstState {
        case 1:
            status.text = "Введите только параметры своего приложения с my.telegram.org. Не вводите номер телефона, код входа или пароль. Данные не отправляются в Lunelle или GitHub."
        case 4:
            status.text = "Включена локальная коррекция. Telegram и его сетевая часть не запущены. Старые параметры не показываются. Введите оба правильных параметра своего приложения. Журнал чатов и сеансы не меняются этой формой, но Telegram может потребовать заново подтвердить вход."
        case 3:
            status.text = "Профиль подписи не даёт Lunelle доступ к требуемой группе приложения. Telegram не запущен. Требуется корректная подпись с тем же идентификатором и командой Apple. Не удаляйте приложение."
        default:
            status.text = "Хранилище недоступно, заблокировано или повреждено. Разблокируйте iPhone, полностью закройте и снова откройте Lunelle. Ничего не сброшено."
        }
        NotificationCenter.default.addObserver(self, selector: #selector(clearFields), name: UIApplication.willResignActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(enterBackground), name: UIApplication.didEnterBackgroundNotification, object: nil)
    }

    private var permitsInput: Bool { (firstState == 1 || firstState == 4) && !saved }
    @objc private func clearFields() {
        idField.text = nil; hashField.text = nil
    }
    @objc private func enterBackground() {
        backgroundGeneration &+= 1
        clearFields()
    }
    @objc private func savePair() {
        guard permitsInput, !authenticating else { return }
        guard BuildConfig.lunelleValidate(id: idField.text ?? "", hash: hashField.text ?? "") else {
            status.text = "Проверьте положительный числовой API ID и hash из 32 шестнадцатеричных символов."
            tableView.reloadData(); return
        }
        // No credential strings are copied into an alert or diagnostic.
        let replacing = firstState == 4
        let confirmation = UIAlertController(
            title: replacing ? "Заменить параметры приложения?" : "Сохранить параметры приложения?",
            message: replacing ? "Заменяется только локальная запись API ID/hash. Может потребоваться обычный повторный вход в Telegram. Содержимое чатов и данные сеансов эта форма не изменяет." : "Параметры будут храниться только в связке ключей этого приложения. После закрытия и нового запуска потребуется обычная авторизация Telegram.",
            preferredStyle: .alert)
        confirmation.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        confirmation.addAction(UIAlertAction(title: replacing ? "Заменить" : "Сохранить", style: replacing ? .destructive : .default) { [weak self] _ in
            self?.confirmOwnerAndSave(replacing: replacing)
        })
        present(confirmation, animated: true)
    }

    private func confirmOwnerAndSave(replacing: Bool) {
        guard permitsInput, !authenticating, replacing == (firstState == 4) else { return }
        let apiId = idField.text ?? "", hash = hashField.text ?? ""
        guard BuildConfig.lunelleValidate(id: apiId, hash: hash) else { return }
        clearFields()
        view.endEditing(true)
        let context = LAContext()
        // Device passcode or Face ID only; do not solicit a Telegram password.
        guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) else {
            report("Подтверждение владельца недоступно. Установите код-пароль iPhone, затем повторите. Ничего не изменилось.")
            return
        }
        let generation = backgroundGeneration
        authenticating = true
        save.isEnabled = false
        Task { @MainActor [weak self] in
            var accepted = false
            do {
                accepted = try await context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: "Подтвердите сохранение параметров приложения Lunelle")
            } catch {
                // Do not compose errors from APIs; display only a fixed message.
            }
            context.invalidate()
            // A system authentication dialog may briefly leave the app inactive.
            // Never wait/retry from the background; require this same foreground generation.
            if accepted {
                for _ in 0..<4 {
                    if UIApplication.shared.applicationState != .inactive { break }
                    try? await Task.sleep(nanoseconds: 150_000_000)
                }
            }
            guard let self else { return }
            self.authenticating = false
            self.save.isEnabled = true
            guard accepted, self.permitsInput, generation == self.backgroundGeneration, self.view.window != nil,
                  UIApplication.shared.applicationState == .active else {
                self.report("Подтверждение отменено или недоступно. Ничего не изменилось.")
                return
            }
            guard BuildConfig.lunelleSave(id: apiId, hash: hash, replacing: replacing) else {
                self.report("Не сохранено. Проверьте код-пароль, подпись, разблокировку и переключатель коррекции в Настройках iOS. Старые данные не сброшены.")
                return
            }
            self.saved = true
            self.report("Параметры сохранены. Выключите «Коррекция API при следующем запуске» в Настройках iOS → Приложения → Lunelle, если эта опция включена. Полностью закройте Lunelle через переключатель приложений и откройте снова. Обычный вход Telegram будет доступен только после проверки подписи и параметров.")
        }
    }

    private func report(_ message: String) {
        status.text = message
        tableView.reloadData()
    }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int { permitsInput ? 4 : 1 }
    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
        cell.selectionStyle = .none
        let child: UIView = [status as UIView, idField, hashField, save][indexPath.row]
        child.removeFromSuperview()
        child.translatesAutoresizingMaskIntoConstraints = false
        cell.contentView.addSubview(child)
        let g = cell.contentView.layoutMarginsGuide
        NSLayoutConstraint.activate([child.leadingAnchor.constraint(equalTo: g.leadingAnchor),child.trailingAnchor.constraint(equalTo: g.trailingAnchor),
            child.topAnchor.constraint(equalTo: g.topAnchor),child.bottomAnchor.constraint(equalTo: g.bottomAnchor),
            child.heightAnchor.constraint(greaterThanOrEqualToConstant: indexPath.row == 0 ? 1 : 44)])
        return cell
    }
}
