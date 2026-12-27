"""ADR-211: SR Tools puts back the Fusion preferences sparkCAD needs on every connection and checks that they held."""
import types

from srdp_lifecycle import fusion_settings as fs

NS = types.SimpleNamespace
RIGHT = {'defaultDesignType': 0, 'isAutomaticSaveOnCloseEnabled': False, 'isAllowReferencesDuringEditInPlace': True}


class Group(object):
    """A Fusion preference group. `stuck` names preferences Fusion refuses to change."""

    def __init__(self, stuck=(), **values):
        object.__setattr__(self, 'values', dict(values))
        object.__setattr__(self, 'stuck', set(stuck))
        object.__setattr__(self, 'written', [])

    def __getattr__(self, name):
        try:
            return self.values[name]
        except KeyError:
            raise AttributeError(name)

    def __setattr__(self, name, value):
        self.written.append(name)
        if name not in self.stuck:
            self.values[name] = value


class Commands(object):
    """Fusion's text commands Options.Get and Options.Set, with the answers in Fusion's own words."""

    def __init__(self, stuck=(), **values):
        self.values = dict({'EIPContextType2': 'Virtual', 'DefaultNewComponentType': '1',
                            'NewComponentRelationshipBehavior': 'CreateAutomatically'}, **values)
        self.stuck, self.written = set(stuck), []

    def __call__(self, text):
        verb, option, *value = text.split(' ')
        if option not in self.values:
            return 'no option %s' % option
        if verb == 'Options.Set':
            self.written.append(option)
            if option not in self.stuck:
                self.values[option] = value[0]
            return ''
        assert verb == 'Options.Get'
        return 'Option id %s (name Some name) has value %s\n' % (option, self.values[option])


def prefs(general=None, design=None, stuck=()):
    g = Group(stuck, defaultDesignType=2, isAutomaticSaveOnCloseEnabled=True, userInterfaceTheme=1, panZoomOrbitShortcuts=3)
    d = Group(stuck, isAllowReferencesDuringEditInPlace=False, isJointPreviewAnimated=True)
    g.values.update(general or {})
    d.values.update(design or {})
    return NS(generalPreferences=g, productPreferences=NS(itemByName=lambda name: d if name == 'Design' else None)), g, d


def states(results):
    return {r['key']: r['state'] for r in results}


def test_wrong_settings_are_put_back_and_read_back():
    p, g, d = prefs()
    assert states(fs.enforce(p)) == {'design_type': 'put_back', 'save_on_close': 'put_back', 'edit_in_place': 'put_back'}
    assert {k: v for k, v in dict(g.values, **d.values).items() if k in RIGHT} == RIGHT


def test_the_engineers_own_look_and_mouse_are_never_written():
    p, g, d = prefs()
    fs.enforce(p)
    assert set(g.written + d.written) == set(RIGHT)
    assert (g.userInterfaceTheme, g.panZoomOrbitShortcuts, d.isJointPreviewAnimated) == (1, 3, True)


def test_right_settings_are_left_alone():
    p, g, d = prefs(general={'defaultDesignType': 0, 'isAutomaticSaveOnCloseEnabled': False},
                    design={'isAllowReferencesDuringEditInPlace': True})
    assert set(states(fs.enforce(p)).values()) == {'ok'}
    assert g.written == d.written == []


def test_a_setting_fusion_does_not_keep_is_a_failure_not_a_success():
    p, _g, _d = prefs(stuck=['isAutomaticSaveOnCloseEnabled'])
    results = fs.enforce(p)
    assert states(results)['save_on_close'] == 'failed'
    assert 'kept True' in [r for r in results if r['key'] == 'save_on_close'][0]['why']
    assert states(results)['design_type'] == 'put_back'        # one failure never stops the others


def test_an_older_fusion_without_the_setting_is_reported():
    p, g, _d = prefs()
    del g.values['defaultDesignType']
    results = fs.enforce(p)
    assert states(results) == {'design_type': 'failed', 'save_on_close': 'put_back', 'edit_in_place': 'put_back'}


def test_assembly_as_the_default_design_type_is_left_alone_and_hybrid_is_not():
    p, g, _d = prefs(general={'defaultDesignType': 1})
    assert states(fs.enforce(p))['design_type'] == 'ok' and g.defaultDesignType == 1
    p, g, _d = prefs(general={'defaultDesignType': fs.HYBRID})
    assert states(fs.enforce(p))['design_type'] == 'put_back' and g.defaultDesignType == 0


def test_fusion_without_design_preferences_is_reported():
    p, _g, _d = prefs()
    p.productPreferences = NS(itemByName=lambda name: None)
    assert states(fs.enforce(p))['edit_in_place'] == 'failed'


def test_every_connection_checks_again_and_a_lost_setting_comes_back_without_a_word():
    p, g, _d = prefs()
    lost = Commands(EIPContextType2='Legacy', DefaultNewComponentType='0', NewComponentRelationshipBehavior='Ask')
    watch = fs.Watch(lambda: p, lost)
    assert set(states(watch.check()).values()) == {'put_back'} and watch.missing() == []
    assert set(states(watch.check()).values()) == {'ok'}
    g.values['defaultDesignType'] = 2                           # Fusion lost it after an update
    assert states(watch.check())['design_type'] == 'put_back' and g.defaultDesignType == 0
    assert watch.missing() == []                                # nothing for the engineer: it is in place again


def test_a_preference_fusion_refuses_is_tried_every_time_and_kept_for_the_save():
    p, g, _d = prefs(stuck=['defaultDesignType'])
    watch = fs.Watch(lambda: p, Commands())
    watch.check()
    line, = watch.missing()
    assert line.startswith('Preferences > General > Default design type = Part Design')
    watch.check()
    assert g.written.count('defaultDesignType') == 2
    g.stuck.clear()
    watch.check()
    assert watch.missing() == [] and g.defaultDesignType == 0


def test_the_reference_type_becomes_timeless_and_is_read_back():
    """ADR-374: editing a part never changes the assembly's file. Fusion stores Timeless as Virtual."""
    fusion = Commands(EIPContextType2='Legacy', DefaultNewComponentType='0')
    assert states(fs.enforce_by_command(fusion)) == {'reference_type': 'put_back', 'new_components': 'put_back',
                                                     'new_relationship': 'ok'}
    assert fusion.values['EIPContextType2'] == 'Virtual' and fusion.values['DefaultNewComponentType'] == '1'
    assert fusion.written == ['EIPContextType2', 'DefaultNewComponentType']


def test_a_fusion_that_does_not_offer_timeless_is_named_for_the_save():
    p, _g, _d = prefs()
    watch = fs.Watch(lambda: p, Commands(stuck=['EIPContextType2'], EIPContextType2='Legacy'))
    watch.check()
    assert watch.missing() == ['Preferences > General > Design > Assembly and Hybrid Designs > Assembly reference type = Timeless']


def test_an_answer_that_cannot_be_read_never_counts_as_right():
    results = fs.enforce_by_command(lambda text: '')
    assert set(states(results).values()) == {'failed'}
