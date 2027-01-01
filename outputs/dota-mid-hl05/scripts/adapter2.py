from pathlib import Path
here=Path(__file__).resolve().parents[1]
p=here/'dragon.lua'
s=p.read_text()
if 'GetItemInSlot' not in s:
    s=s.replace('function U:GetAbilityByName(n)', '''function U:GetItemInSlot(i) return self.raw:GetItemInSlot(i) end
function U:GetMana() return self.raw:GetMana() end
function U:GetMaxMana() return self.raw:GetMaxMana() end
function U:GetLevel() return self.raw:GetLevel() end
function U:HasModifier(k) return self.raw:HasModifier(k) end
function U:GetAbilityByName(n)''')
    p.write_text(s)
p=here/'integrate.py';s=p.read_text()
if 'Action_UseAbilityOnTree' not in s:
    s=s.replace('    return text','''    replace("if a.mode=='point' then bot:Action_UseAbilityOnLocation(a.ability,a.goal)", """if a.mode=='tree' then bot:Action_UseAbilityOnTree(a.ability,a.tree)
            elseif a.mode=='point' then bot:Action_UseAbilityOnLocation(a.ability,a.goal)""")
    return text''')
    p.write_text(s)
