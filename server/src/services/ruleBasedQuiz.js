const LETTERS = ['A', 'B', 'C', 'D'];

const STOPWORDS = new Set([
  'about', 'after', 'also', 'been', 'before', 'being', 'both', 'could', 'each',
  'from', 'have', 'into', 'just', 'like', 'more', 'most', 'only', 'other',
  'over', 'some', 'such', 'than', 'that', 'their', 'them', 'then', 'there',
  'these', 'they', 'this', 'through', 'very', 'were', 'what', 'when', 'where',
  'which', 'while', 'with', 'would', 'your', 'the', 'and', 'for', 'are', 'but',
  'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'has',
]);

function splitSentences(text) {
  return text
    .match(/[^.!?]+[.!?]+/g)
    ?.map((sentence) => sentence.trim())
    .filter((sentence) => sentence.length > 15) ?? [text.trim()];
}

function uniqueWords(sentence) {
  return [...new Set(
    (sentence.match(/\b[A-Za-z]{4,}\b/g) ?? [])
      .filter((word) => !STOPWORDS.has(word.toLowerCase())),
  )];
}

function shuffle(items) {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function buildOptions(correctText, distractors) {
  const options = shuffle(
    [...new Set([correctText, ...distractors].filter(Boolean))].slice(0, 4),
  );

  while (options.length < 4) {
    options.push(`None of the above (${options.length + 1})`);
  }

  const correctIndex = options.indexOf(correctText);
  const correct = LETTERS[correctIndex >= 0 ? correctIndex : 0];

  return {
    options: options.map((text, index) => ({
      letter: LETTERS[index],
      text,
    })),
    correct,
  };
}

function blankQuestion(sentence, allWords) {
  const candidates = uniqueWords(sentence).sort((a, b) => b.length - a.length);
  const target = candidates[0];
  if (!target) return null;

  const blanked = sentence.replace(new RegExp(`\\b${target}\\b`, 'i'), '_____');
  const distractors = shuffle(allWords.filter((word) => word.toLowerCase() !== target.toLowerCase()))
    .slice(0, 3);

  const { options, correct } = buildOptions(target, distractors);
  return {
    question: `Fill in the blank: "${blanked}"`,
    options,
    correct,
  };
}

function detailQuestion(sentence, otherSentences) {
  const snippet = sentence.length > 120 ? `${sentence.slice(0, 117)}...` : sentence;
  const distractors = shuffle(otherSentences.filter((item) => item !== sentence)).slice(0, 3);
  const { options, correct } = buildOptions(snippet, distractors);

  return {
    question: 'Which statement best matches the summary?',
    options,
    correct,
  };
}

function entityQuestion(sentences) {
  const entities = [...new Set(
    sentences.flatMap((sentence) => sentence.match(/\b[A-Z][a-z]{2,}\b/g) ?? []),
  )];

  if (entities.length === 0) return null;

  const entity = entities[0];
  const related = sentences.find((sentence) => sentence.includes(entity)) ?? sentences[0];
  const distractors = shuffle(entities.filter((item) => item !== entity)).slice(0, 3);

  const { options, correct } = buildOptions(entity, distractors);
  return {
    question: `Which name or place appears in the story summary related to: "${related.slice(0, 90)}..."?`,
    options,
    correct,
  };
}

function sequenceQuestion(sentences) {
  if (sentences.length < 2) return null;

  const first = sentences[0];
  const later = sentences[Math.min(2, sentences.length - 1)];
  const { options, correct } = buildOptions(
    'The opening event or setup',
    ['The final outcome only', 'A minor side detail', 'An unrelated topic'],
  );

  return {
    question: `According to the summary, which comes first: "${first.slice(0, 70)}..." or "${later.slice(0, 70)}..."?`,
    options,
    correct,
  };
}

function trueFalseQuestion(sentence) {
  const words = uniqueWords(sentence);
  if (words.length === 0) return null;

  const flipped = sentence.replace(
    new RegExp(`\\b${words[0]}\\b`, 'i'),
    words[1] ?? 'something else',
  );

  const { options, correct } = buildOptions(
    'True',
    ['False', 'Not mentioned', 'Cannot be determined'],
  );

  return {
    question: `True or false: "${sentence.slice(0, 110)}${sentence.length > 110 ? '...' : ''}"`,
    options,
    correct,
  };
}

function genericQuestion(index, summary) {
  const { options, correct } = buildOptions(
    'The summary captures the main ideas of the story',
    [
      'The summary ignores every important detail',
      'The summary is unrelated to the story',
      'The summary only lists random words',
    ],
  );

  return {
    question: `Review question ${index + 1}: What best describes this generated summary? "${summary.slice(0, 90)}..."`,
    options,
    correct,
  };
}

export function generateRuleBasedQuiz(summary, story, _difficulty = 'medium') {
  const summarySentences = splitSentences(summary);
  const storySentences = splitSentences(story);
  const allWords = [...new Set(
    [...summarySentences, ...storySentences].flatMap((sentence) => uniqueWords(sentence)),
  )];

  const builders = [
    () => blankQuestion(summarySentences[0], allWords),
    () => detailQuestion(summarySentences[0], summarySentences.slice(1)),
    () => entityQuestion(summarySentences),
    () => sequenceQuestion(summarySentences),
    () => trueFalseQuestion(summarySentences[Math.min(1, summarySentences.length - 1)]),
  ];

  const questions = [];

  for (const build of builders) {
    const question = build();
    if (question) questions.push(question);
  }

  while (questions.length < 5) {
    questions.push(genericQuestion(questions.length, summary));
  }

  return questions.slice(0, 5);
}
