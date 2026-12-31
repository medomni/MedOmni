"""The authors' side of AgentRx: there is none on this machine, and this says why for each check.

Without these reasons the rules would report that the adapter gives nothing, which is true but says nothing about the
benchmark. Each check names what it would compare once the real cohort can be built.
"""
from medomni.pipeline.evaluate.protocol.parity_rules import NotPossible, ParityRules

NO_COHORT = ("every patient, note, event and label of this set is invented: their dataset creator drops each stay with "
             "no discharge note, and MIMIC-IV-Note 2.2 is not on this machine, so their cohort cannot be formed")
NO_PIPELINE = ("their pipeline cannot be started at all: datasets/data_utils.py, rulebook_learning*.py and "
               "create_split.py are named by their code and missing from their repository")


class AgentRx(ParityRules):
    authors = "the authors' own cohort and pipeline"

    def authors_questions(self):
        raise NotPossible("their question is in this adapter word for word, but the patient it is asked about is "
                          "invented, so there is no question of theirs to put beside it. " + NO_COHORT)

    def authors_key(self):
        raise NotPossible(NO_COHORT)

    def authors_answers(self):
        raise NotPossible("their model never writes an answer: their code reads the next-token scores of Yes and No "
                          "from one forward pass, which an agent cannot do. " + NO_PIPELINE)

    def authors_benchmark_scores(self):
        raise NotPossible("they publish no AUROC of their own over a cohort that can be rebuilt. " + NO_PIPELINE)


if __name__ == "__main__":
    AgentRx.main()
