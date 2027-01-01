        case let .lunellePrivacy(title, route):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: { [weak model] in
                guard let model else { return }
                model.lunellePrivacyRequest.set(lunelleOpenPrivacy(context: model.context, route: route, push: { [weak model] item in
                    model?.push?(item)
                }))
            })
