"""Keep every visible app label and direct return scheme specific to this client."""


def identity(p, menu):
    for lang, title in [('ar', 'تيليجرام'), ('ko', '텔레그램')]:
        p.replace(f'Telegram/Telegram-iOS/{lang}.lproj/InfoPlist.strings',
                  f'"CFBundleDisplayName" = "{title}";', '"CFBundleDisplayName" = "Lunelle Codex";')

    # The original preview remains buildable at the earlier preparatory
    # stage. Exclude both preview delegates and all demo views from this IPA.
    icon = 'TelegramUI/Sources/LunelleIconSystem.swift'
    preview = p.read(icon).split('/// The public compile-only preview starts here,')[1]
    assert '@objc(LunelleUnusedOfflineSceneDelegate)' in preview and 'LunelleIconSystem.set(' in preview
    p.edits[icon] = p.read(icon).split('/// The public compile-only preview starts here,')[0].rstrip() + '\n'
    p.replace(icon, 'import SettingsUI\n', '')
    p.replace('SettingsUI/BUILD', '\t\t"Sources/**/*.swift",\n    ]),',
              '''        "Sources/**/*.swift",
    ], exclude = [
        "Sources/LunelleDemoController.swift",
        "Sources/LunelleDemoState.swift",
        "Sources/Themes/LunelleAppearancePanel.swift",
    ]),''')

    display = 'Display/Source/LunelleAppearance.swift'
    p.replace(display, 'english: "Original", russian: "Основная"', 'english: "Violet", russian: "Фиолетовая"')
    p.replace(display, 'CGSize(width: 88, height: 23)', 'CGSize(width: 130, height: 25)')
    p.replace(display, 'private let mark = CAShapeLayer()', 'private let mark = UIImageView(image: UIImage(named: "LunelleRoastPreview"))')
    p.section(display, '        self.backgroundColor = UIColor(red:', '        self.word.isAccessibilityElement', '''        self.isUserInteractionEnabled = false
        self.isAccessibilityElement = true
        self.accessibilityTraits = .header
        self.accessibilityLabel = "Lunelle Codex"
        self.backgroundColor = UIColor(red: 0.32, green: 0.22, blue: 0.75, alpha: 1.0)
        self.layer.cornerRadius = 12.5
        self.mark.clipsToBounds = true
        self.mark.layer.cornerRadius = 8.5
        self.mark.contentMode = .scaleAspectFit
        self.addSubview(self.mark)
        self.word.font = UIFont.systemFont(ofSize: 13, weight: .semibold)
        self.word.textColor = .white
        self.word.text = "Lunelle Codex"
''')
    p.section(display, '        self.mark.frame = CGRect(', '\n    }', '''        self.mark.frame = CGRect(x: (bounds.width - natural.width) / 2 + 5, y: (bounds.height - 17) / 2, width: 17, height: 17)
        self.word.frame = CGRect(x: self.mark.frame.maxX + 5, y: 0, width: 97, height: bounds.height)''')
    p.replace('TelegramUI/Components/ChatListHeaderComponent/Sources/ChatListTitleComponent.swift',
              'component.title.text + ", Lunelle"', 'component.title.text + ", Lunelle Codex"')
    p.replace(menu, 'tr("Плашка Lunelle", "Lunelle badge")', 'tr("Плашка Lunelle Codex", "Lunelle Codex badge")')
