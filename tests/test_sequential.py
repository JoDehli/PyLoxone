"""Sequential against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "sq000000-0000-0000-ffff000000000001"


async def test_sequences_as_select():
    control = make_control("Sequential", UUID, ["activeSequence"],
                           details={"sequences": [{"id": 4, "name": "Gustav"}, {"id": 8, "name": "Karl"}]})
    selects = build(Platform.SELECT, control)
    (select,) = selects
    assert select.options == ["Off", "Gustav", "Karl"]
    await push([select], activeSequence=8)
    assert select.current_option == "Karl"
    await select.async_select_option("Gustav")
    await select.async_select_option("Off")
    assert selects.sent == ["triggerSequence/4", "triggerSequence/0"]
