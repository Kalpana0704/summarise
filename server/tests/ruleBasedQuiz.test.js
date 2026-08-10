import { describe, expect, it } from 'vitest';
import { generateRuleBasedQuiz } from '../src/services/ruleBasedQuiz.js';

const story = `
  Ram lived in a small village near the river. Every morning he walked to school with his sister.
  One day, a heavy storm flooded the roads and the teacher cancelled classes.
  Ram helped his neighbors move their belongings to higher ground before the water rose further.
  After the storm, the village worked together to rebuild the broken bridge.
`;

const summary = `
  Ram lives in a riverside village and walks to school with his sister.
  A storm floods the village, classes are cancelled, and Ram helps neighbors move to safety.
  The community later rebuilds the broken bridge together.
`;

describe('generateRuleBasedQuiz', () => {
  it('returns five structured multiple-choice questions', () => {
    const questions = generateRuleBasedQuiz(summary, story, 'medium');

    expect(questions).toHaveLength(5);
    for (const question of questions) {
      expect(question.question).toBeTypeOf('string');
      expect(question.options).toHaveLength(4);
      expect(question.options.map((opt) => opt.letter)).toEqual(['A', 'B', 'C', 'D']);
      expect(['A', 'B', 'C', 'D']).toContain(question.correct);
    }
  });
});
