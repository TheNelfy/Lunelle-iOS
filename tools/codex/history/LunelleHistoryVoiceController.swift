// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit
import AVFoundation
import OpusBinding

/// Telegram voice messages are Ogg Opus. Feed bounded PCM buffers directly to
/// the audio engine, with no exported or temporary decrypted audio file.
private final class LunelleOpusStream {
    private let queue = DispatchQueue(label: "app.lunelle.codex.voice", qos: .userInitiated)
    private let url: URL
    private var reader: OggOpusReader?
    init(url: URL) { self.url = url }

    func next(_ completion: @escaping (AVAudioPCMBuffer?, Bool) -> Void) {
        self.queue.async {
            if self.reader == nil { self.reader = OggOpusReader(path: self.url.path) }
            guard let reader = self.reader, let format = AVAudioFormat(standardFormatWithSampleRate: 48000, channels: 2),
                  let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 24_000),
                  let channels = buffer.floatChannelData else {
                DispatchQueue.main.async { completion(nil, false) }
                return
            }
            var frames = 0
            var status: Int32 = 0
            while frames < 24_000 - 5760 {
                status = reader.lunelleRead(left: channels[0].advanced(by: frames), right: channels[1].advanced(by: frames), frames: 5760)
                if status <= 0 { break }
                frames += Int(status)
            }
            buffer.frameLength = AVAudioFrameCount(frames)
            let ok = status >= 0
            DispatchQueue.main.async { completion(buffer.frameLength == 0 ? nil : buffer, ok) }
        }
    }
}

final class LunelleHistoryVoiceController: UIViewController {
    private let url: URL
    private let russian: Bool
    private let engine = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private let button = UIButton(type: .system)
    private let status = UILabel()
    private var stream: LunelleOpusStream?
    private var queued = 0
    private var position: Int64 = 0
    private var eof = false
    private var playing = false

    init(url: URL, russian: Bool) {
        self.url = url
        self.russian = russian
        super.init(nibName: nil, bundle: nil)
    }
    required init?(coder: NSCoder) { return nil }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.title = self.russian ? "Аудио" : "Audio"
        self.view.backgroundColor = .systemGroupedBackground
        self.status.font = .monospacedDigitSystemFont(ofSize: 23, weight: .medium)
        self.status.numberOfLines = 0
        self.status.textAlignment = .center
        self.status.text = "0:00"
        self.button.setPreferredSymbolConfiguration(.init(pointSize: 64), forImageIn: .normal)
        self.button.addTarget(self, action: #selector(toggle), for: .touchUpInside)
        let stack = UIStackView(arrangedSubviews: [self.button, self.status])
        stack.spacing = 20
        stack.axis = .vertical
        stack.translatesAutoresizingMaskIntoConstraints = false
        self.view.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.centerXAnchor.constraint(equalTo: self.view.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: self.view.centerYAnchor),
            stack.widthAnchor.constraint(lessThanOrEqualTo: self.view.widthAnchor, constant: -40)
        ])
        self.engine.attach(self.player)
        self.engine.connect(self.player, to: self.engine.mainMixerNode, format: AVAudioFormat(standardFormatWithSampleRate: 48000, channels: 2))
        self.updateButton()
        NotificationCenter.default.addObserver(self, selector: #selector(stop), name: UIApplication.didEnterBackgroundNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(stop), name: AVAudioSession.interruptionNotification, object: nil)
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        self.stop()
    }

    private func updateButton() {
        self.button.setImage(UIImage(systemName: self.playing ? "pause.circle.fill" : "play.circle.fill"), for: .normal)
        self.button.accessibilityLabel = self.playing ? (self.russian ? "Пауза" : "Pause") : (self.russian ? "Воспроизвести" : "Play")
    }

    @objc private func toggle() {
        if self.playing {
            self.player.pause()
            self.playing = false
            self.updateButton()
            return
        }
        do {
            if self.stream == nil {
                try self.engine.start()
                self.stream = LunelleOpusStream(url: self.url)
                self.position = 0
                self.status.text = "0:00"
                for _ in 0..<3 { self.enqueue() }
            }
            self.player.play()
            self.playing = true
            self.updateButton()
        } catch {
            self.fail()
        }
    }

    @objc private func stop() {
        self.stream = nil
        self.playing = false
        self.eof = false
        self.queued = 0
        self.player.stop()
        self.engine.stop()
        self.updateButton()
    }

    private func fail() {
        self.stop()
        self.status.text = self.russian ? "Аудио недоступно" : "Audio unavailable"
    }

    private func enqueue() {
        guard let stream, !self.eof else { return }
        stream.next { [weak self, weak stream] buffer, ok in
            guard let self, let stream, self.stream === stream else { return }
            guard ok else { self.fail(); return }
            guard let buffer else {
                self.eof = true
                if self.queued == 0 {
                    if self.position == 0 { self.fail() } else { self.stop() }
                }
                return
            }
            self.queued += 1
            let frames = Int64(buffer.frameLength)
            self.player.scheduleBuffer(buffer, completionCallbackType: .dataPlayedBack) { [weak self, weak stream] _ in
                DispatchQueue.main.async { [weak self, weak stream] in
                    guard let self, let stream, self.stream === stream else { return }
                    self.position += frames
                    self.queued -= 1
                    let seconds = self.position / 48000
                    self.status.text = String(format: "%lld:%02lld", seconds / 60, seconds % 60)
                    if self.eof && self.queued == 0 { self.stop() } else { self.enqueue() }
                }
            }
        }
    }
}
