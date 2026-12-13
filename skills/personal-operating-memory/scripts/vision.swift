import Foundation
import Vision
import AppKit

// Local OCR and contact sheets. No image bytes leave this process.
struct Frame: Codable {
    let index: Int
    let time: Double
    let timestamp: String
    let path: String
}
struct Manifest: Decodable { let frames: [Frame] }
struct TextLine: Codable {
    let text: String
    let confidence: Float
    let box: [Double]
}
struct OCRFrame: Codable {
    let index: Int
    let time: Double
    let timestamp: String
    let path: String
    let lines: [TextLine]
    let error: String?
}
struct OCRResult: Codable {
    let engine: String
    let box_coordinates: String
    let frames: [OCRFrame]
}

guard CommandLine.arguments.count == 3 else {
    fputs("Usage: vision-tool frames.json output-directory\n", stderr)
    exit(2)
}
let manifestURL = URL(fileURLWithPath: CommandLine.arguments[1])
let out = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
let manifest = try JSONDecoder().decode(Manifest.self, from: Data(contentsOf: manifestURL))
var results: [OCRFrame] = []
for frame in manifest.frames {
    autoreleasepool {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesCPUOnly = true
        request.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
        request.usesLanguageCorrection = false
        request.minimumTextHeight = 0.006
        var lines: [TextLine] = []
        var failure: String? = nil
        do {
            try VNImageRequestHandler(url: URL(fileURLWithPath: frame.path), options: [:]).perform([request])
            for observation in request.results ?? [] {
                guard let candidate = observation.topCandidates(1).first else { continue }
                let b = observation.boundingBox
                lines.append(TextLine(text: candidate.string, confidence: candidate.confidence,
                                      box: [Double(b.minX), Double(b.minY), Double(b.width), Double(b.height)]))
            }
        } catch { failure = String(describing: error) }
        results.append(OCRFrame(index: frame.index, time: frame.time, timestamp: frame.timestamp,
                                path: frame.path, lines: lines, error: failure))
        print("OCR \(frame.index): \(lines.count) lines\(failure.map { " error=\($0)" } ?? "")")
    }
}
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
let result = OCRResult(engine: "Apple Vision", box_coordinates: "normalized [x,y,width,height], origin bottom-left", frames: results)
try encoder.encode(result).write(to: out.appendingPathComponent("ocr.json"), options: .atomic)

let sheetDir = out.appendingPathComponent("contact-sheets", isDirectory: true)
try FileManager.default.createDirectory(at: sheetDir, withIntermediateDirectories: true)
let columns = 4, perSheet = 20
let firstImage = manifest.frames.first.flatMap { NSImage(contentsOfFile: $0.path) }
let portrait = firstImage.map { $0.size.height > $0.size.width } ?? false
let cellW: CGFloat = 320, cellH: CGFloat = portrait ? 420 : 190
for start in stride(from: 0, to: manifest.frames.count, by: perSheet) {
    try autoreleasepool {
        let batch = Array(manifest.frames[start..<min(start + perSheet, manifest.frames.count)])
        let rows = Int(ceil(Double(batch.count) / Double(columns)))
        let canvas = NSImage(size: NSSize(width: CGFloat(columns) * cellW, height: CGFloat(rows) * cellH))
        canvas.lockFocus()
        NSColor(calibratedWhite: 0.08, alpha: 1).setFill()
        NSRect(origin: .zero, size: canvas.size).fill()
        for (i, frame) in batch.enumerated() {
            guard let picture = NSImage(contentsOfFile: frame.path) else { continue }
            let x = CGFloat(i % columns) * cellW
            let y = CGFloat(rows - 1 - i / columns) * cellH
            let ratio = min((cellW - 12) / picture.size.width, (cellH - 42) / picture.size.height)
            let size = NSSize(width: picture.size.width * ratio, height: picture.size.height * ratio)
            picture.draw(in: NSRect(x: x + (cellW-size.width)/2, y: y + 34 + (cellH-42-size.height)/2,
                                    width: size.width, height: size.height))
            let label = "#\(frame.index)  \(frame.timestamp)"
            (label as NSString).draw(at: NSPoint(x: x+12, y: y+9), withAttributes: [
                .font: NSFont.monospacedSystemFont(ofSize: 17, weight: .medium), .foregroundColor: NSColor.white
            ])
        }
        canvas.unlockFocus()
        guard let tiff = canvas.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff),
              let png = bitmap.representation(using: .png, properties: [:]) else { throw NSError(domain: "ContactSheet", code: 1) }
        let name = String(format: "sheet_%02d.png", start / perSheet + 1)
        try png.write(to: sheetDir.appendingPathComponent(name), options: .atomic)
    }
}
