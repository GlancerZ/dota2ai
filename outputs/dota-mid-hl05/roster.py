"""Hero IDs for HL are local labels. Only the original 2 heroes are eligible for lane50."""
ORIGINAL=('windrunner','void_spirit')
NEW=('nevermore','puck','ember_spirit','dragon_knight')
BOTS=ORIGINAL+NEW
NAMES=dict(zip(BOTS,['风行者','虚无之灵','影魔','帕克','灰烬之灵','龙骑士']))
def settings():
    H=['CONFIG.roles.'+n+'=2; CONFIG.heroes.'+n+'='+str(i) for i,n in enumerate(NEW,4)]
    return '\n'.join(H)+"""
CONFIG.casts.nevermore={'nevermore_shadowraze1','self',345}
CONFIG.casts.puck={'puck_waning_rift','point',385}
CONFIG.casts.ember_spirit={'ember_spirit_flame_guard','self',372}
CONFIG.casts.dragon_knight={'dragon_knight_breathe_fire','point',545}
"""
