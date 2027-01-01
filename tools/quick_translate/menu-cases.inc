        case let .quickTranslationTarget(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                let strings = model.context.sharedContext.currentPresentationData.with { $0.strings }
                let ru = strings.baseLanguageCode.lowercased().hasPrefix("ru")
                let selected = LunelleQuickTranslationTarget.current()
                var actions = LunelleQuickTranslationTarget.allCases.map { item in
                    AlertScreen.Action(title: (item == selected ? "✓  " : "") + item.title(russian: ru), action: { item.save() })
                }
                actions.append(.init(title: strings.Common_Cancel))
                model.present?(AlertScreen(context: model.context, configuration: .init(actionAlignment: .vertical), title: title, text: ru ? "Показывать при удержании сообщения, когда Telegram разрешает ручной перевод. Сам выбор ничего не отправляет." : "Shown when you hold a message and Telegram permits manual translation. Choosing a language sends nothing.", actions: actions))
            })
        case let .quickExcluded(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                model.push?(translationSettingsController(context: model.context))
            })
