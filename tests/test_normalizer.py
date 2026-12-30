import json

import pytest

from matcher.taxonomy.normalizer import TAXONOMY_PATH, extract_skills


def skills(text):
    return extract_skills(text)["canonical_skills"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("NodeJS, Vue 3, C++, sklearn", ["cpp", "nodejs", "scikit-learn", "vue"]),
        ("Node.js, Vue.js, C++, scikit-learn", ["cpp", "nodejs", "scikit-learn", "vue"]),
        ("C#, .NET and ASP.NET", ["aspnet", "csharp", "dotnet"]),
        ("I know Python.", ["python"]),
        ("C/C++, CI/CD", ["c", "ci-cd", "cpp"]),
        ("Skills: Python, Go, R, C", ["c", "go", "python", "r"]),
        ("python, go, rust", ["go", "python", "rust"]),
        ("Golang developer", ["go"]),
        ("React Native", ["react-native"]),
        ("machine   learning\nand AI", ["artificial-intelligence", "machine-learning"]),
    ],
)
def test_matches(text, expected):
    assert skills(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Good leadership at Google",
        "I want to go to the office",
        "A go-getter with good goals",
        "Reactive and rapid research",
        "R&D department, C-level meetings",
        "John C. Smith said ai paid",
        "Javanese, Pythonic, sqlalchemy",
    ],
)
def test_false_positive_traps(text):
    assert skills(text) == []


def test_google_sheets_is_not_go():
    assert skills("Google Sheets & good leadership") == ["google-sheets"]


def test_duplicates_are_collapsed():
    result = extract_skills("Python, python, py, PYTHON3")
    assert result["canonical_skills"] == ["python"]
    assert result["matched_aliases"] == ["PYTHON3", "Python", "py", "python"]


@pytest.mark.parametrize("text", ["", "   \n\t", "!!! ??? ..."])
def test_empty_or_noise(text):
    assert extract_skills(text) == {"canonical_skills": [], "matched_aliases": []}


def test_non_string_rejected():
    with pytest.raises(TypeError):
        extract_skills(None)


def test_taxonomy_size_and_unique_aliases():
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    aliases = [a for values in taxonomy.values() for a in values]
    assert len(taxonomy) >= 60 and len(aliases) >= 80
    assert len(aliases) == len(set(aliases))
