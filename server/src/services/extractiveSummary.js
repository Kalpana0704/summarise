const STOPWORDS = new Set([
  'about', 'after', 'also', 'been', 'before', 'being', 'both', 'could', 'each',
  'from', 'have', 'into', 'just', 'like', 'more', 'most', 'only', 'other',
  'over', 'some', 'such', 'than', 'that', 'their', 'them', 'then', 'there',
  'these', 'they', 'this', 'through', 'very', 'were', 'what', 'when', 'where',
  'which', 'while', 'with', 'would', 'your', 'the', 'and', 'for', 'are', 'but',
  'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'has',
  'his', 'how', 'its', 'may', 'new', 'now', 'old', 'see', 'way', 'who', 'did',
  'get', 'got', 'let', 'put', 'say', 'she', 'too', 'use',
]);

function splitSentences(text) {
  return text
    .match(/[^.!?]+[.!?]+/g)
    ?.map((sentence) => sentence.trim())
    .filter((sentence) => sentence.length > 20) ?? [text.trim()];
}

function wordFrequency(text) {
  const words = text.toLowerCase().match(/\b[a-z]{3,}\b/g) ?? [];
  const freq = {};

  for (const word of words) {
    if (!STOPWORDS.has(word)) {
      freq[word] = (freq[word] ?? 0) + 1;
    }
  }

  return freq;
}

function scoreSentence(sentence, freq) {
  const words = sentence.toLowerCase().match(/\b[a-z]{3,}\b/g) ?? [];
  if (words.length === 0) return 0;

  const contentScore = words.reduce((sum, word) => sum + (freq[word] ?? 0), 0);
  return contentScore / words.length;
}

export function extractiveSummary(text, maxSentences = 4) {
  const sentences = splitSentences(text);
  if (sentences.length <= maxSentences) {
    return sentences.join(' ');
  }

  const freq = wordFrequency(text);
  const ranked = sentences
    .map((sentence, index) => ({
      sentence,
      index,
      score: scoreSentence(sentence, freq),
    }))
    .sort((a, b) => b.score - a.score)
    .slice(0, maxSentences)
    .sort((a, b) => a.index - b.index);

  return ranked.map((item) => item.sentence).join(' ');
}
