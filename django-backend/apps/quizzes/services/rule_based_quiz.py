import random
import re

LETTERS = ['A', 'B', 'C', 'D']
STOPWORDS = {
    'about', 'after', 'also', 'been', 'before', 'being', 'both', 'could', 'each',
    'from', 'have', 'into', 'just', 'like', 'more', 'most', 'only', 'other',
    'over', 'some', 'such', 'than', 'that', 'their', 'them', 'then', 'there',
    'these', 'they', 'this', 'through', 'very', 'were', 'what', 'when', 'where',
    'which', 'while', 'with', 'would', 'your', 'the', 'and', 'for', 'are', 'but',
    'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'has',
}


def split_sentences(text):
    found = re.findall(r'[^.!?]+[.!?]+', text or '')
    sentences = [sentence.strip() for sentence in found if len(sentence.strip()) > 15]
    return sentences or [(text or '').strip()]


def unique_words(sentence):
    words = re.findall(r'\b[A-Za-z]{4,}\b', sentence or '')
    seen = []
    for word in words:
        if word.lower() not in STOPWORDS and word not in seen:
            seen.append(word)
    return seen


def shuffle(items):
    copy = list(items)
    random.shuffle(copy)
    return copy


def build_options(correct_text, distractors):
    unique = []
    for item in [correct_text, *distractors]:
        if item and item not in unique:
            unique.append(item)
    options = shuffle(unique[:4])
    while len(options) < 4:
        options.append(f'None of the above ({len(options) + 1})')
    correct_index = options.index(correct_text) if correct_text in options else 0
    return {
        'options': [{'letter': LETTERS[index], 'text': text} for index, text in enumerate(options)],
        'correct': LETTERS[correct_index],
    }


def blank_question(sentence, all_words):
    candidates = sorted(unique_words(sentence), key=len, reverse=True)
    if not candidates:
        return None
    target = candidates[0]
    blanked = re.sub(rf'\b{re.escape(target)}\b', '_____', sentence, count=1, flags=re.IGNORECASE)
    distractors = shuffle([
        word for word in all_words if word.lower() != target.lower()
    ])[:3]
    built = build_options(target, distractors)
    return {
        'question': f'Fill in the blank: "{blanked}"',
        'options': built['options'],
        'correct': built['correct'],
    }


def detail_question(sentence, other_sentences):
    snippet = f'{sentence[:117]}...' if len(sentence) > 120 else sentence
    distractors = shuffle([item for item in other_sentences if item != sentence])[:3]
    built = build_options(snippet, distractors)
    return {
        'question': 'Which statement best matches the summary?',
        'options': built['options'],
        'correct': built['correct'],
    }


def entity_question(sentences):
    entities = []
    for sentence in sentences:
        for match in re.findall(r'\b[A-Z][a-z]{2,}\b', sentence):
            if match not in entities:
                entities.append(match)
    if not entities:
        return None
    entity = entities[0]
    related = next((sentence for sentence in sentences if entity in sentence), sentences[0])
    distractors = shuffle([item for item in entities if item != entity])[:3]
    built = build_options(entity, distractors)
    return {
        'question': (
            f'Which name or place appears in the story summary related to: "{related[:90]}..."?'
        ),
        'options': built['options'],
        'correct': built['correct'],
    }


def sequence_question(sentences):
    if len(sentences) < 2:
        return None
    first = sentences[0]
    later = sentences[min(2, len(sentences) - 1)]
    built = build_options(
        'The opening event or setup',
        ['The final outcome only', 'A minor side detail', 'An unrelated topic'],
    )
    return {
        'question': (
            f'According to the summary, which comes first: "{first[:70]}..." '
            f'or "{later[:70]}..."?'
        ),
        'options': built['options'],
        'correct': built['correct'],
    }


def true_false_question(sentence):
    words = unique_words(sentence)
    if not words:
        return None
    built = build_options('True', ['False', 'Not mentioned', 'Cannot be determined'])
    clipped = sentence if len(sentence) <= 110 else f'{sentence[:110]}...'
    return {
        'question': f'True or false: "{clipped}"',
        'options': built['options'],
        'correct': built['correct'],
    }


def generic_question(index, summary):
    built = build_options(
        'The summary captures the main ideas of the story',
        [
            'The summary ignores every important detail',
            'The summary is unrelated to the story',
            'The summary only lists random words',
        ],
    )
    return {
        'question': (
            f'Review question {index + 1}: What best describes this generated summary? '
            f'"{summary[:90]}..."'
        ),
        'options': built['options'],
        'correct': built['correct'],
    }


def generate_rule_based_quiz(summary, story, _difficulty='medium'):
    summary_sentences = split_sentences(summary)
    story_sentences = split_sentences(story)
    all_words = []
    for sentence in [*summary_sentences, *story_sentences]:
        for word in unique_words(sentence):
            if word not in all_words:
                all_words.append(word)

    builders = [
        lambda: blank_question(summary_sentences[0], all_words),
        lambda: detail_question(summary_sentences[0], summary_sentences[1:]),
        lambda: entity_question(summary_sentences),
        lambda: sequence_question(summary_sentences),
        lambda: true_false_question(summary_sentences[min(1, len(summary_sentences) - 1)]),
    ]
    questions = []
    for build in builders:
        question = build()
        if question:
            questions.append(question)
    while len(questions) < 5:
        questions.append(generic_question(len(questions), summary))
    return questions[:5]
