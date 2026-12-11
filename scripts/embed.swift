// Reads a JSON array of passages or queries and returns their English sentence vectors.
import Foundation
import NaturalLanguage

let model = NLEmbedding.sentenceEmbedding(for: .english)
guard let model else { fatalError("Install the macOS English sentence embedding model") }
let input = FileHandle.standardInput.readDataToEndOfFile()
let passages = try JSONDecoder().decode([String].self, from: input)
struct Batch: Encodable {
    let revision: Int
    let dimension: Int
    let vectors: [[Double]]
}
let vectors = try passages.map { passage in
    guard let v = model.vector(for: passage) else {
        throw NSError(domain: "SentenceEmbedding", code: 1)
    }
    return v
}
let batch = Batch(revision: model.revision, dimension: model.dimension, vectors: vectors)
FileHandle.standardOutput.write(try JSONEncoder().encode(batch))
