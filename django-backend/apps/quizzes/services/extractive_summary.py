import re


STOPWORDS = {
    'about', 'after', 'also', 'been', 'before', 'being', 'both', 'could', 'each',
    'from', 'have', 'into', 'just', 'like', 'more', 'most', 'only', 'other',
    'over', 'some', 'such', 'than', 'that', 'their', 'them', 'then', 'there',
    'these', 'they', 'this', 'through', 'very', 'were', 'what', 'when', 'where',
    'which', 'while', 'with', 'would', 'your', 'the', 'and', 'for', 'are', 'but',
    'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'has',
    'his', 'how', 'its', 'may', 'new', 'now', 'old', 'see', 'way', 'who', 'did',
    'get', 'got', 'let', 'put', 'say', 'she', 'too', 'use',
}


def split_sentences(text):
    found = re.findall(r'[^.!?]+[.!?]+', text or '')
    sentences = [sentence.strip() for sentence in found if len(sentence.strip()) > 20]
    return sentences or [text.strip()]


def word_frequency(text):
    freq = {}
    for word in re.findall(r'\b[a-z]{3,}\b', (text or '').lower()):
        if word not in STOPWORDS:
            freq[word] = freq.get(word, 0) + 1
    return freq


def score_sentence(sentence, freq):
    words = re.findall(r'\b[a-z]{3,}\b', sentence.lower())
    if not words:
        return 0
    return sum(freq.get(word, 0) for word in words) / len(words)


def extractive_summary(text, max_sentences=4):
    sentences = split_sentences(text)
    if len(sentences) <= max_sentences:
        return ' '.join(sentences)

    freq = word_frequency(text)
    ranked = [
        {'sentence': sentence, 'index': index, 'score': score_sentence(sentence, freq)}
        for index, sentence in enumerate(sentences)
    ]
    ranked.sort(key=lambda item: item['score'], reverse=True)
    chosen = sorted(ranked[:max_sentences], key=lambda item: item['index'])
    return ' '.join(item['sentence'] for item in chosen)
