"""Keep every visible app label and direct return scheme specific to this client."""


def identity(p, menu):
    # Preserve the native tour, page controls, localization and snapshots.
    # The ARM64 simulator has no GL intro. It can still display the real mark.
    intro = 'RMIntro/Sources/platform/ios/RMIntroViewController.m'
    p.replace(intro, '    bool _loadedView;', '''    UIImageView *_lunelleMark;
    bool _loadedView;''')
    p.replace(intro, '        _englishStrings = englishStrings;', '''        englishStrings[@"Tour.Title1"] = @"Lunelle Codex";
        englishStrings[@"Tour.Text1"] = @"An independent **Telegram** client for iPhone.";
        _englishStrings = englishStrings;''')
    # Animate the cover instead of showing the first GL frame behind it.
    animation = p.read(intro).split('- (void)animateIn {')[1].split('- (void)loadGL')[0]
    p.replace(intro, animation, animation.replace('_glkView.', '_lunelleMark.'))
    p.replace(intro, '- (void)loadGL\n{', '''- (void)updateLunelleMark
{
    CGFloat width = MAX(1.0, _pageScrollView.bounds.size.width);
    CGFloat progress = MIN(1.0, MAX(0.0, _pageScrollView.contentOffset.x / width));
    _lunelleMark.alpha = _glkView == nil ? 1.0 : 1.0 - progress;
    _glkView.alpha = _lunelleMark.image == nil ? 1.0 : progress;
}

- (void)loadGL
{''')
    p.replace(intro, '        [self startTimer];\n        _isOpenGLLoaded = true;',
              '''        [self updateLunelleMark];
        [self startTimer];
        _isOpenGLLoaded = true;''')
    p.replace(intro, '    [_pageScrollView setPage:0];', '''    [_pageScrollView setPage:0];
    _lunelleMark = [[UIImageView alloc] initWithImage:[UIImage imageNamed:@"LunelleWelcome"]];
    _lunelleMark.isAccessibilityElement = NO;
    _lunelleMark.layer.cornerCurve = kCACornerCurveContinuous;
    _lunelleMark.clipsToBounds = YES;
    [self.view addSubview:_lunelleMark];
    [self updateLunelleMark];''')
    p.replace(intro, '    _glkView.frame = CGRectChangedOriginY(_glkView.frame, glViewY - statusBarHeight);',
              '''    _glkView.frame = CGRectChangedOriginY(_glkView.frame, glViewY - statusBarHeight);
    CGFloat side = floor(MIN(144.0, MAX(72.0, pageY * 0.48)));
    CGFloat top = MAX(20.0, self.view.safeAreaInsets.top);
    CGFloat y = top + MAX(0.0, floor((pageY + 20.0 - top - side) / 2.0));
    _lunelleMark.frame = CGRectMake(floor((self.view.bounds.size.width - side) / 2.0), y, side, side);
    _lunelleMark.layer.cornerRadius = side * 0.224;
    [self updateLunelleMark];''')
    p.replace(intro, '- (void)scrollViewDidScroll:(UIScrollView *)scrollView\n{',
              '''- (void)scrollViewDidScroll:(UIScrollView *)scrollView
{
    [self updateLunelleMark];''')
    p.replace(intro, '- (UIView *)createAnimationSnapshot {', '''- (UIView *)createAnimationSnapshot {
    if (_lunelleMark.alpha > 0.5 && _lunelleMark.image != nil) {
        UIView *mark = [_lunelleMark snapshotViewAfterScreenUpdates:NO];
        mark.frame = _lunelleMark.frame;
        return mark;
    }''')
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
