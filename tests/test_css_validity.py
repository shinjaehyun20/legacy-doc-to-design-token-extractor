from dtx.css_validity import valid_declaration


def test_invalid_literal_does_not_override_prior_author_rule():
    for prop, value in [
        ("color", "madeup"),
        ("padding", "4px cat"),
        ("margin", "0px 1px 2px 3px 4px"),
        ("border-radius", "4px /"),
        ("border-color", "rgb(255,0,0) invalid"),
        ("border", "4px 8px red"),
        ("background", "green nonsense"),
        ("background", "red, url(paper.png)"),
        ("box-shadow", "abc banana"),
        ("box-shadow", "2px 2px -3px black"),
        ("width", "tall"),
        ("font-weight", "1001"),
        ("font", "bogus bold 13px Arial"),
        ("font", "italic oblique 12px serif"),
        ("font", "14px/bad Arial"),
        ("font", '18px "heading" serif'),
    ]:
        assert not valid_declaration(prop, value), (prop, value)


def test_supported_and_unresolved_values_can_still_win_the_cascade():
    for prop, value in [
        ("color", "CanvasText"),
        ("color", "rgb(25 87 192 / .55)"),
        ("color", "oklch(0.55 0.2 50)"),
        ("color", "inherit"),
        ("background", "url(paper.png) center / cover no-repeat #f2e0ca"),
        ("background", "linear-gradient(red, blue), silver"),
        ("border", "1pt dashed currentColor"),
        ("padding", "calc(1em + 3px) 2%"),
        ("padding-top", "var(--control-padding)"),
        ("row-gap", "normal"),
        ("margin", "-2px auto"),
        ("width", "fit-content(10ch)"),
        ("height", "5dvh"),
        ("font-size", "2cqw"),
        ("font-family", '"Aptos", sans-serif'),
        ("font", "menu"),
        ("font", 'italic small-caps 700 condensed 16px/1.4 "Aptos", serif'),
        ("box-shadow", "inset 0 2px 4px #1234, 0 0 1px red"),
        ("border-radius", "2px 5px / 1px 3%"),
    ]:
        assert valid_declaration(prop, value), (prop, value)
