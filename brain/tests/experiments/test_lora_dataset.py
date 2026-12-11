from experiments.lora.make_dataset import _touches_eval_subject


def test_a_discovery_about_an_eval_subject_is_left_out_whatever_the_accents() -> None:
    assert _touches_eval_subject("Flor da Vitória-Régia", "Plantas Aquáticas")


def test_a_discovery_whose_topic_names_an_eval_subject_is_left_out() -> None:
    assert _touches_eval_subject("Brilhando na Noite", "insetos bioluminescentes")


def test_a_discovery_about_another_subject_is_kept() -> None:
    assert not _touches_eval_subject("Cachoeiras", "cachoeiras")
