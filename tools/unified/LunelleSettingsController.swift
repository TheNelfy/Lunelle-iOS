import Foundation
import UIKit
import Display
import SwiftSignalKit
import TelegramPresentationData
import ItemListUI
import AccountContext
import AlertComponent

public func lunelleSettingsTitle(_ strings: PresentationStrings) -> String {
    return strings.baseLanguageCode.lowercased().hasPrefix("ru") ? "Настройки Lunelle" : "Lunelle Settings"
}

private struct LunelleLocalSettings: Equatable {
    let toolbar: Bool
    let badge: Bool
    let alternateIcon: String?
    let supportsIcons: Bool
    let changingIcon: Bool
}

private final class LunelleSettingsModel {
    let context: AccountContext
    let state: ValuePromise<LunelleLocalSettings>
    private var iconRequestInFlight = false
    private var observers: [NSObjectProtocol] = []
    var present: ((ViewController) -> Void)?
    var push: ((ViewController) -> Void)?

    init(context: AccountContext) {
        self.context = context
        let bindings = context.sharedContext.applicationBindings
        self.state = ValuePromise(LunelleLocalSettings(toolbar: LunellePreferences.formattingToolbarEnabled, badge: LunelleAppearance.badgeEnabled, alternateIcon: bindings.getAlternateIconName(), supportsIcons: !bindings.getAvailableAlternateIcons().isEmpty, changingIcon: false), ignoreRepeated: true)
        for name in [LunelleAppearance.badgeChanged, LunellePreferences.formattingChanged, UIApplication.didBecomeActiveNotification] {
            observers.append(NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in self?.refresh() })
        }
    }
    deinit {
        for observer in observers { NotificationCenter.default.removeObserver(observer) }
    }
    func refresh() {
        let bindings = context.sharedContext.applicationBindings
        state.set(LunelleLocalSettings(toolbar: LunellePreferences.formattingToolbarEnabled, badge: LunelleAppearance.badgeEnabled, alternateIcon: bindings.getAlternateIconName(), supportsIcons: !bindings.getAvailableAlternateIcons().isEmpty, changingIcon: iconRequestInFlight))
    }
    func chooseIcon(_ index: Int) {
        guard LunelleAppearance.icons.indices.contains(index), !iconRequestInFlight else { return }
        let bindings = context.sharedContext.applicationBindings
        let name = LunelleAppearance.icons[index].id
        guard !bindings.getAvailableAlternateIcons().isEmpty, bindings.getAlternateIconName() != name else { return }
        iconRequestInFlight = true
        refresh()
        bindings.requestSetAlternateIconName(name, { [weak self] success in
            DispatchQueue.main.async {
                guard let self else { return }
                self.iconRequestInFlight = false
                self.refresh()
                if !success {
                    let pd = self.context.sharedContext.currentPresentationData.with { $0 }
                    let ru = pd.strings.baseLanguageCode.lowercased().hasPrefix("ru")
                    self.present?(AlertScreen(context: self.context, configuration: .init(actionAlignment: .vertical), title: ru ? "Иконка не изменена" : "Icon not changed", text: ru ? "iOS не применила иконку. Попробуйте ещё раз." : "iOS did not apply the icon. Please try again.", actions: [.init(title: pd.strings.Common_OK)]))
                }
            }
        })
    }
}

private struct LunelleSettingsEntry: ItemListNodeEntry {
    enum Content: Equatable {
        case header(String)
        case toolbar(String, Bool)
        case badge(String, Bool)
        case icon(index: Int, name: String, status: String, enabled: Bool)
        case backup(String)
        // ARCHIVE_CONTENT_INSERT
        case footer(String)
    }
    let stableId: Int32
    let section: ItemListSectionId
    let content: Content

    static func < (lhs: LunelleSettingsEntry, rhs: LunelleSettingsEntry) -> Bool { lhs.stableId < rhs.stableId }
    func item(presentationData: ItemListPresentationData, arguments: Any) -> ListViewItem {
        let model = arguments as! LunelleSettingsModel
        switch content {
        case let .header(title):
            return ItemListSectionHeaderItem(presentationData: presentationData, text: title, sectionId: section)
        case let .toolbar(title, enabled):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: title, value: enabled, sectionId: section, style: .blocks, updated: { value in
                LunellePreferences.setFormattingToolbarEnabled(value)
                model.refresh()
            })
        case let .badge(title, enabled):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: title, value: enabled, sectionId: section, style: .blocks, updated: { value in
                LunelleAppearance.setBadge(value)
                model.refresh()
            })
        case let .icon(index, title, status, enabled):
            let info = LunelleAppearance.icons[index]
            let image = UIImage(named: info.preview, in: Bundle.main, compatibleWith: nil).map { src in
                UIGraphicsImageRenderer(size: CGSize(width: 34, height: 34)).image { _ in
                    UIBezierPath(roundedRect: CGRect(x: 0, y: 0, width: 34, height: 34), cornerRadius: 8).addClip()
                    src.draw(in: CGRect(x: 0, y: 0, width: 34, height: 34))
                }
            }
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: image, title: title, enabled: enabled, label: status, labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .none, action: {
                model.chooseIcon(index)
            })
        case let .backup(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: { [model] in
                lunelleShowAppearanceBackup(context: model.context, present: { [weak model] controller in model?.present?(controller) })
            })
        // ARCHIVE_ACTION_INSERT
        case let .footer(text):
            return ItemListTextItem(presentationData: presentationData, text: .plain(text), sectionId: section)
        }
    }
}

public func lunelleSettingsController(context: AccountContext) -> ViewController {
    let model = LunelleSettingsModel(context: context)
    let signal = combineLatest(queue: .mainQueue(), context.sharedContext.presentationData, model.state.get())
    |> deliverOnMainQueue
    |> map { pd, local -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let ru = pd.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        func tr(_ r: String, _ e: String) -> String { ru ? r : e }
        let presentationData = ItemListPresentationData(pd)
        var entries = [
            LunelleSettingsEntry(stableId: 0, section: 0, content: .header(tr("СООБЩЕНИЯ", "MESSAGES"))),
            LunelleSettingsEntry(stableId: 1, section: 0, content: .toolbar(tr("Панель форматирования", "Formatting toolbar"), local.toolbar)),
            LunelleSettingsEntry(stableId: 2, section: 0, content: .footer(tr("До 12 действий: новая строка, очистка, цитата, спойлер, жирный, курсив, моноширинный, ссылка, подчёркивание, зачёркивание, блок кода и дата (при поддержке редактора).", "Up to 12 actions: new line, clear, quote, spoiler, bold, italic, monospace, link, underline, strikethrough, code block and date (where supported)."))),
            LunelleSettingsEntry(stableId: 10, section: 1, content: .header(tr("ОФОРМЛЕНИЕ", "APPEARANCE"))),
            LunelleSettingsEntry(stableId: 11, section: 1, content: .badge(tr("Плашка Lunelle", "Lunelle badge"), local.badge)),
            LunelleSettingsEntry(stableId: 12, section: 1, content: .footer(tr("Плашка заменяет обычный заголовок чатов, только когда ей хватает места. Системная строка не меняется.", "Replaces the normal Chats title only when there is space. The system status bar is unchanged."))),
            LunelleSettingsEntry(stableId: 20, section: 2, content: .header(tr("ИКОНКА ПРИЛОЖЕНИЯ", "APP ICON")))
        ]
        for (index, icon) in LunelleAppearance.icons.enumerated() {
            entries.append(LunelleSettingsEntry(stableId: Int32(21 + index), section: 2, content: .icon(index: index, name: ru ? icon.russian : icon.english, status: icon.id == local.alternateIcon ? tr("Выбрана", "Selected") : "", enabled: local.supportsIcons && !local.changingIcon)))
        }
        if !local.supportsIcons {
            entries.append(LunelleSettingsEntry(stableId: 25, section: 2, content: .footer(tr("На этом устройстве iOS не разрешает смену иконки.", "iOS does not support changing the icon on this device."))))
        }
        entries.append(LunelleSettingsEntry(stableId: 30, section: 3, content: .header(tr("ЛОКАЛЬНЫЕ ДАННЫЕ", "LOCAL DATA"))))
        entries.append(LunelleSettingsEntry(stableId: 31, section: 3, content: .backup(lunelleAppearanceBackupTitle(pd.strings))))
        entries.append(LunelleSettingsEntry(stableId: 32, section: 3, content: .footer(tr("Локальная копия отдельных настроек оформления. Не сохраняет аккаунты, переписку или вход. Для повторного входа используйте обычное «Добавить аккаунт» в настройках.", "Local backup of selected appearance settings only. It does not store accounts, messages or sign-in data. To sign in again, use the standard Add Account in Settings."))))
        // ARCHIVE_ROWS_INSERT
        let controllerState = ItemListControllerState(presentationData: presentationData, title: .text(lunelleSettingsTitle(pd.strings)), leftNavigationButton: nil, rightNavigationButton: nil, backNavigationButton: ItemListBackButton(title: pd.strings.Common_Back))
        let listState = ItemListNodeState(presentationData: presentationData, entries: entries, style: .blocks, animateChanges: false)
        return (controllerState, (listState, model))
    }
    let controller = ItemListController(context: context, state: signal)
    model.present = { [weak controller] item in controller?.present(item, in: .window(.root), blockInteraction: true) }
    model.push = { [weak controller] item in controller?.push(item) }
    controller.didAppear = { [weak model] _ in model?.refresh() }
    return controller
}
