// Inspect simulator screenshots locally. No image data leaves the Mac.
import Foundation
import Vision

guard CommandLine.arguments.count == 3 else { exit(2) }
let image = URL(fileURLWithPath: CommandLine.arguments[1])
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["en-US"]
request.usesLanguageCorrection = false
request.customWords = ["Lunelle", "Codex"]
try VNImageRequestHandler(url: image, options: [:]).perform([request])
let result = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
    .joined(separator: " ").lowercased().filter { $0.isLetter }
let phrase = CommandLine.arguments[2].lowercased().filter { $0.isLetter }
guard result.contains("codex"), result.contains(phrase) else {
    print("Expected app notice absent in", image.lastPathComponent)
    exit(1)
}
print("Verified visible app title and notice in", image.lastPathComponent)
