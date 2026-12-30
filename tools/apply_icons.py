#!/usr/bin/env python3
"""Apply after tools/prepare.py, once per fresh pinned upstream checkout."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from PIL import Image, ImageDraw

PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
DESIGNS = ["Roast", "Terra", "Ink", "Jade"]
ASSETS = Path(__file__).resolve().parent / "appearance"

def read(path):
    return path.read_bytes().decode('utf-8')

def write(path, text):
    path.write_bytes(text.encode('utf-8'))

def replace(path, old, new):
    data = read(path)
    if data.count(old) != 1:
        raise ValueError(f"Unexpected source anchor in {path}: {old[:65]}")
    write(path, data.replace(old, new))

def segment(path, start, end, new):
    data = read(path)
    if data.count(start) != 1 or data.count(end) != 1:
        raise ValueError(f"Unexpected block in {path}: {start[:65]}")
    replace(path, data[data.index(start):data.index(end, data.index(start))], new)

def original_design(style):
    # Drawing masters, 1024x1024, full-bleed and opaque; iOS applies the app mask.
    colors = dict(Roast=("#573c30","#30221e","#f6ede2"),
                  Terra=("#b46347","#884131","#fff1dc"),
                  Ink=("#242329","#131319","#e9e2d5"),
                  Jade=("#294b42","#172d2b","#d8edce"))
    top, bottom, ink = colors[style]
    def rgb(h): return tuple(bytes.fromhex(h[1:]))
    r1, r2 = rgb(top), rgb(bottom)
    img = Image.new("RGB", (1024,1024)); d = ImageDraw.Draw(img)
    for y in range(1024):
        t = y / 1023
        d.line((0,y,1023,y), fill=tuple(round(a*(1-t)+b*t) for a,b in zip(r1,r2)))
    mask = Image.new("L", img.size)
    m = ImageDraw.Draw(mask)
    # Deliberate two-dot speech silhouette, not a plane, bird or Telegram mark.
    m.rounded_rectangle((240,244,784,714), radius=225, fill=255)
    m.polygon([(348,621),(310,804),(526,685)],fill=255)
    if style == "Ink":
        m.rounded_rectangle((282,285,742,673),radius=189,fill=0)
        m.polygon([(379,599),(362,718),(503,647)],fill=0)
        for x in [439,579]: m.ellipse((x-29,449,x+29,507),fill=255)
    else:
        for x in [439,579]: m.ellipse((x-34,432,x+34,500),fill=0)
    if style == "Jade":
        # Offset copper-colored echo behind the bubble, joined by a narrow gap.
        d.arc((206,205,824,756), 203, 305, fill="#b8ab7e", width=17)
    img.paste(ink,(0,0,1024,1024),mask)
    return img

def render_icons(root):
    app=root/"Telegram/Telegram-iOS"
    for design in DESIGNS:
        master=original_design(design)
        directory=app/"LunelleIconPreviews"
        directory.mkdir(exist_ok=True)
        for scale in [2,3]:
            master.resize((60*scale,60*scale), Image.Resampling.LANCZOS).save(directory/f"Lunelle{design}Preview@{scale}x.png")
        if design=="Roast":
            # Use the very same full-bleed master for the Composer primary and
            # its preference thumbnail. The system still applies its own mask.
            composer = app/"Telegram.icon"
            master.save(composer/"Assets/LunelleRoast.png")
            spec = composer/"icon.json"
            doc = json.loads(read(spec))
            group, = doc["groups"]
            group["layers"] = [{"image-name":"LunelleRoast.png","name":"Original","glass":False}]
            group["shadow"]["opacity"] = 0
            group["specular"] = False
            write(spec,json.dumps(doc,indent=2)+"\n")
            continue
        owner="Lunelle"+design
        directory=app/(owner+".alticon")
        directory.mkdir(exist_ok=True)
        slots={"":(60,[2,3]),"Pad":(76,[1,2]),"PadPro":(83.5,[2]),"Spotlight":(40,[1,2,3]),"Settings":(29,[1,2,3]),"Notification":(20,[1,2,3])}
        for role,(point,scales) in slots.items():
            for s in scales:
                side=round(point*s)
                suffix="" if s==1 else f"@{s}x"
                master.resize((side,side), Image.Resampling.LANCZOS).save(directory/(owner+role+suffix+".png"))

def apply(root):
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise RuntimeError("Unexpected upstream revision")
    build=root/"Telegram/BUILD"
    if '<string>Lunelle</string>' not in read(build):
        raise RuntimeError("Run tools/prepare.py first")
    ui=root/"submodules/TelegramUI/Sources"
    themes=root/"submodules/SettingsUI/Sources/Themes"
    appearance=root/"submodules/Display/Source"
    for dest in [ui/"LunelleIconSystem.swift",themes/"LunelleAppearancePanel.swift",appearance/"LunelleAppearance.swift"]:
        if dest.exists(): raise RuntimeError(f"Already applied: {dest}")
        shutil.copyfile(ASSETS/dest.name, dest)
    segment(build, 'alternate_icon_folders = [', 'composer_icon_folders = ', '''alternate_icon_folders = ["LunelleTerra", "LunelleInk", "LunelleJade"]

filegroup(
    name = "LunelleIconPreviews",
    srcs = glob(["Telegram-iOS/LunelleIconPreviews/*.png"]),
)

''')
    replace(build,'        #":DefaultAppIcon",', '        ":LunelleIconPreviews",')
    render_icons(root)

    delegate=ui/"AppDelegate.swift"
    segment(delegate, '        }, getAvailableAlternateIcons: {', '        }, forceOrientation: {', '''        }, getAvailableAlternateIcons: {
            guard application.supportsAlternateIcons else { return [] }
            return LunelleAppearance.icons.map { icon in
                PresentationAppIcon(name: icon.id ?? "LunelleOriginal", imageName: icon.preview, isDefault: icon.id == nil)
            }
        }, getAlternateIconName: {
            return application.alternateIconName
        }, requestSetAlternateIconName: { name, completion in
            LunelleIconSystem.set(name, application: application, completion: completion)
''')
    public = 'if apiId == 0 {' in read(delegate)
    if public:
        replace(root/"Telegram/Telegram-iOS/main.m",'@"Application", @"AppDelegate"', 'nil, @"LunelleOfflineAppDelegate"')
        replace(build,'<string>SceneDelegate</string>', '<string>LunelleOfflineSceneDelegate</string>')

    st=themes/"ThemeSettingsController.swift"
    replace(st, '''            case let .iconItem(theme, strings, icons, isPremium, value):
                return ThemeSettingsAppIconItem(theme: theme, strings: strings, systemStyle: .glass, sectionId: self.section, icons: icons, isPremium: isPremium, currentIconName: value, updated: { icon in
                    arguments.selectAppIcon(icon)
                }, tag: ThemeSettingsEntryTag.icon)''', '''            case let .iconItem(_, strings, _, _, _):
                let bindings = arguments.context.sharedContext.applicationBindings
                let russian = strings.baseLanguageCode.lowercased().hasPrefix("ru")
                return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: russian ? "Иконка и плашка Lunelle" : "Lunelle icon and badge", label: "", labelStyle: .text, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                    let panel = LunelleAppearancePanel(russian: russian, offline: false, supported: { !bindings.getAvailableAlternateIcons().isEmpty }, currentIcon: { bindings.getAlternateIconName() }, requestIcon: { name, done in
                        bindings.requestSetAlternateIconName(name, done)
                    })
                    bindings.presentNativeController(UINavigationController(rootViewController: panel))
                }, tag: ThemeSettingsEntryTag.icon)''')
    replace(st, '''    if !availableAppIcons.isEmpty {
        entries.append(.iconHeader(presentationData.theme, strings.Appearance_AppIcon.uppercased()))
        entries.append(.iconItem(presentationData.theme, presentationData.strings, availableAppIcons, isPremium, currentAppIconName))
    }''', '''    entries.append(.iconHeader(presentationData.theme, strings.Appearance_AppIcon.uppercased()))
    entries.append(.iconItem(presentationData.theme, presentationData.strings, availableAppIcons, isPremium, currentAppIconName))''')
    # Remove the old eagerly checked/optimistic Premium picker; all requests
    # now go through the live native panel, without account or Premium lookups.
    for old in ['    let selectAppIcon: (PresentationAppIcon) -> Void\n',
                '        selectAppIcon: @escaping (PresentationAppIcon) -> Void,\n',
                '        self.selectAppIcon = selectAppIcon\n']:
        replace(st, old, "")
    segment(st,"    }, selectAppIcon: { icon in","    }, editTheme: { theme in","")
    replace(st,'    currentAppIconName.set(currentAppIcon?.name ?? "Blue")','    currentAppIconName.set(currentAppIcon?.name)')
    # Root in the ordinary online state only; do not replace connecting, searching,
    # editing, selection count, archive/folder names, lock, proxy, or account status.
    title=root/"submodules/TelegramUI/Components/ChatListTitleView/Sources/ChatListTitleView.swift"
    replace(title,'    public var hasProxy: Bool\n','    public var allowsLunelleBadge: Bool = false\n    public var hasProxy: Bool\n')
    chat=root/"submodules/ChatListUI/Sources/ChatListController.swift"
    line='                titleContent = NetworkStatusTitle(text: defaultTitle, activity: false, hasProxy: isRoot && hasProxy, connectsViaProxy: connectsViaProxy, isPasscodeSet: isRoot && isPasscodeSet, isManuallyLocked: isRoot && isManuallyLocked, peerStatus: peerStatus)'
    replace(chat,line,line+'\n                titleContent.allowsLunelleBadge = isRoot')
    host=root/"submodules/TelegramUI/Components/ChatListHeaderComponent/Sources/ChatListTitleComponent.swift"
    anchor='        private var component: ChatListTitleComponent?'
    replace(host,anchor,anchor+'''
        private let lunelleBadge = LunelleChatBadgeView(frame: .zero)
        private weak var lunelleState: EmptyComponentState?
        override init(frame: CGRect) {
            super.init(frame: frame)
            lunelleBadge.isHidden = true
            self.addSubview(lunelleBadge)
            NotificationCenter.default.addObserver(self, selector: #selector(lunelleBadgeChanged), name: LunelleAppearance.badgeChanged, object: nil)
        }
        required init?(coder: NSCoder) { return nil }
        @objc private func lunelleBadgeChanged() {
            lunelleState?.updated(transition: .immediate, isLocal: true)
        }
''')
    end='            titleTransition.setFrame(view: titleView, frame: CGRect(origin: CGPoint(x: titleOffset, y: 0.0), size: availableSize))'
    replace(host,end,end+'''

            self.lunelleState = state
            let fit = LunelleChatBadgeView.fittedSize
            let show = LunelleAppearance.badgeEnabled && component.title.allowsLunelleBadge
                && !component.title.activity && !component.title.isPasscodeSet
                && !component.title.hasProxy && component.title.peerStatus == nil
                && maxTitleX - minTitleX >= fit.width && availableSize.height >= fit.height
                && !self.traitCollection.preferredContentSizeCategory.isAccessibilityCategory
            self.lunelleBadge.isHidden = !show
            titleView.isHidden = show
            if show {
                let x = max(minTitleX, min((availableSize.width - fit.width) / 2, maxTitleX - fit.width))
                self.lunelleBadge.frame = CGRect(x: floor(x), y: floor((availableSize.height - fit.height) / 2), width: fit.width, height: fit.height)
                self.lunelleBadge.accessibilityLabel = component.title.text + ", Lunelle"
            }
''')
    print("Installed three original alternate icons, default/reset, live settings and optional app-owned badge. Preview isolated:",public)

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("upstream",type=Path)
    apply(p.parse_args().upstream.resolve())
