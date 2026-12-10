"""Bounded CPU recurrent DKT. Input is the previous (concept, outcome) pair."""

import numpy as np


class DKT:
    def __init__(self, concepts, width=12, seed=42):
        self.rng = np.random.default_rng(seed)
        self.inputs = self.rng.normal(0, 0.1, (2 * concepts, width))
        self.recurrent = self.rng.normal(0, 0.1, (width, width))
        self.output = self.rng.normal(0, 0.1, (width, concepts))
        self.bias = np.zeros(concepts)

    @property
    def weights(self):
        return self.inputs, self.recurrent, self.output, self.bias

    def step(self, hidden, skill, outcome):
        return np.tanh(self.inputs[2 * skill + outcome] + hidden @ self.recurrent)

    def score(self, hidden, skill):
        logit = hidden @ self.output[:, skill] + self.bias[skill]
        return float(1 / (1 + np.exp(-np.clip(logit, -30, 30))))

    def predict(self, sequence):
        hidden = np.zeros(self.inputs.shape[1])
        for skill, outcome in sequence:
            yield self.score(hidden, skill)
            hidden = self.step(hidden, skill, outcome)

    def epoch(self, sequences, rate=0.06):
        for i in self.rng.permutation(len(sequences)):
            sequence = sequences[i]
            hidden = [np.zeros(self.inputs.shape[1])]
            probabilities = []
            for skill, outcome in sequence:
                probabilities.append(self.score(hidden[-1], skill))
                hidden.append(self.step(hidden[-1], skill, outcome))
            gi, gr, go, gb = (np.zeros_like(w) for w in self.weights)
            carry = np.zeros_like(hidden[0])
            for t in reversed(range(len(sequence))):
                skill, outcome = sequence[t]
                error = probabilities[t] - outcome
                delta = carry * (1 - hidden[t + 1] ** 2)
                gi[2 * skill + outcome] += delta
                gr += np.outer(hidden[t], delta)
                go[:, skill] += error * hidden[t]
                gb[skill] += error
                carry = delta @ self.recurrent.T + error * self.output[:, skill]
            for weight, gradient in zip(self.weights, (gi, gr, go, gb), strict=True):
                weight -= rate * np.clip(gradient / len(sequence), -1, 1)
