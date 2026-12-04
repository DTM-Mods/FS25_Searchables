"""Offline tests of FS25_Searchables: loads the mod's real Lua files (in modDesc.xml order) into Lua 5.1 through lupa,
with small stubs for the game engine, and exercises the search logic, the map search and the GUI hooks.

Usage: python tests/test_offline.py            (needs: pip install lupa)
       python tests/test_offline.py map        only tests with "map" in their name
Exit code 0 when every test passes. Every test gets a fresh Lua state.
Check messages start with the IDs of the requirements they check (docs/specs/, e.g. "QRY-014 t7 finds the T7").
SEARCHABLES_ROOT=<folder> tests another copy of the mod (an unzipped build) instead of this repository."""
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

import lupa.lua51 as lua51   # Lua 5.1 like the game; plain lupa.LuaRuntime is a newer Lua

ROOT = os.environ.get("SEARCHABLES_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="searchables_test_")
# GIANTS Lua has `continue`, Lua 5.1 doesn't: same replacement as .github/ci/fs25_mod.py (keeps line numbers)
CONTINUE_RE = re.compile(r"(?<![\w.:'\"])continue(?![\w])")

MODDESC = ET.parse(os.path.join(ROOT, "modDesc.xml")).getroot()
SCRIPTS = [e.get("filename") for e in MODDESC.find("extraSourceFiles")]
ACTIONS = [e.get("name") for e in MODDESC.find("actions")]
TEXTS = {e.get("name"): e.get("text")
         for e in ET.parse(os.path.join(ROOT, "translations", "translation_en.xml")).getroot().iter("text")}


def read(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


# ------------------------------------------------------------------------------------------------ engine stubs (Lua)
STUBS = r'''
g_currentModName = "FS25_Searchables"
g_time = 0
CALLS, LOG, DRAWN, EVENTS, CONSOLE, LISTENERS = {}, {}, {}, {}, {}, {}
function hit(name) CALLS[name] = (CALLS[name] or 0) + 1 end
function calls(name) return CALLS[name] or 0 end

-- test helpers
function eq(actual, expected, what)
    if actual ~= expected then
        error(string.format("%s: expected <%s>, got <%s>", what or "value", tostring(expected), tostring(actual)), 2)
    end
end
function near(actual, expected, what)
    if type(actual) ~= "number" or math.abs(actual - expected) > 1e-6 then
        error(string.format("%s: expected about %s, got %s", what or "value", tostring(expected), tostring(actual)), 2)
    end
end
function names(list, field)
    local t = {}
    for i, entry in ipairs(list) do t[i] = tostring(entry[field or "name"]) end
    return table.concat(t, " | ")
end
function logged(text)
    for _, line in ipairs(LOG) do if line:find(text, 1, true) then return true end end
    return false
end

local function logger(kind)
    return function(fmt, ...) table.insert(LOG, kind .. ": " .. string.format(fmt, ...)) end
end
Logging = {info = logger("info"), warning = logger("warning"), error = logger("error")}

Utils = {
    getFilename = function(name, dir) return dir .. name end,
    appendedFunction = function(old, new) return function(...) if old ~= nil then old(...) end; return new(...) end end,
    overwrittenFunction = function(old, new) return function(self, ...) return new(self, old, ...) end end,
    limitTextToWidth = function(text) return text end,
}
function string.trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
function math.clamp(v, low, high) return math.min(math.max(v, low), high) end
function utf8Strlen(s) return pyLen(s) end
function utf8ToLower(s) return pyLower(s) end
MathUtil = {vector2Length = function(x, z) return math.sqrt(x * x + z * z) end}
function getNormalizedScreenValues(x, y) return x / 1920, y / 1080 end

-- Class(): what the game's classes have (class, superClass, isa)
function Class(members, parent)
    members = members or {}
    if parent ~= nil then setmetatable(members, {__index = parent}) end
    members.class = function() return members end
    members.superClass = function() return parent end
    members.isa = function(self, other)
        local c = self:class()
        while c ~= nil do
            if c == other then return true end
            c = c.superClass()
        end
        return false
    end
    return {__index = members}
end
-- a game class with the given functions; functions listed by name only count their calls
function gameClass(name, functions, parent)
    local class = {}
    local mt = Class(class, parent)
    class.new = function(fields) return setmetatable(fields or {}, mt) end
    for key, value in pairs(functions or {}) do
        if type(key) == "number" then
            class[value] = function() hit(name .. "." .. value) end
        else
            class[key] = value
        end
    end
    _G[name] = class
    return class
end

-- GUI elements: just the tree, visibility, position and text
El = {}
El.__index = El
function El.new(t)
    t = t or {}
    t.elements = t.elements or {}
    t.absPosition = t.absPosition or {0, 0}
    t.absSize = t.absSize or {0, 0}
    if t.visible == nil then t.visible = true end
    for _, child in ipairs(t.elements) do child.parent = t end
    return setmetatable(t, El)
end
function El:addElement(child) child.parent = self; table.insert(self.elements, child) end
function El:delete()
    if self.parent ~= nil then
        for i, child in ipairs(self.parent.elements) do
            if child == self then table.remove(self.parent.elements, i); break end
        end
    end
    self.parent = nil
    self.isDeleted = true
end
function El:getIsVisible()
    local element = self
    while element ~= nil do
        if element.visible == false then return false end
        element = element.parent
    end
    return true
end
function El:setVisible(visible) self.visible = visible end
function El:getDescendants(predicate, found)
    found = found or {}
    for _, child in ipairs(self.elements) do
        if predicate == nil or predicate(child) then table.insert(found, child) end
        child:getDescendants(predicate, found)
    end
    return found
end
function El:getDescendantById(id) return self:getDescendants(function(e) return e.id == id end)[1] end
function El:updateAbsolutePosition() end
function El:setAbsolutePosition(x, y)
    local dx, dy = x - self.absPosition[1], y - self.absPosition[2]
    self.absPosition = {x, y}
    for _, child in ipairs(self:getDescendants()) do
        child.absPosition = {child.absPosition[1] + dx, child.absPosition[2] + dy}
    end
end
function El:setText(text) self.text = text end
function El:getText() return self.text or "" end
function El:setForcePressed(pressed) self.forcePressed = pressed; self.isCapturingInput = pressed end   -- TextInput
function El:openIme() self.imeOpened = true end
function El:reloadData() self.reloads = (self.reloads or 0) + 1 end
function El:update(dt) end

local function buildElement(node, target)
    local element = El.new({typeName = node.tag, id = node.attrs.id, profile = node.attrs.profile, text = node.attrs.text,
        target = target, absSize = {0.15, 0.03}})
    if node.tag == "TextInput" then element.text = "" end
    for _, child in ipairs(node.children) do element:addElement(buildElement(child, target)) end
    return element
end
g_gui = {
    screens = {},
    loadProfiles = function(self, filename) hit("loadProfiles"); PROFILES_LOADED = filename end,
    -- builds the elements of the mod's real gui xml (pyXmlNodes) under the parent
    loadGuiRec = function(self, xmlFile, key, parent, target)
        for _, node in ipairs(pyXmlNodes(xmlFile)) do parent:addElement(buildElement(node, target)) end
    end,
    getIsDialogVisible = function() return false end,
    getIsGuiVisible = function() return GUI_VISIBLE == true end,
    changeScreen = function(self, source, screenClass) hit("changeScreen"); CHANGED_SCREEN = screenClass end,
}
Input = {MOUSE_BUTTON_LEFT = 1}
RenderText = {ALIGN_LEFT = 0, ALIGN_CENTER = 1, ALIGN_RIGHT = 2}
-- what is drawn: DRAWN has the texts; RENDERED the texts with size, color and alignment; RECTS the filled rectangles;
-- OVERLAYS each overlay render with its file, size, position and color
RENDERED, RECTS, OVERLAYS = {}, {}, {}
TEXT_COLOR, TEXT_ALIGN = {1, 1, 1, 1}, 0
function setTextAlignment(align) TEXT_ALIGN = align end
function setTextColor(r, g, b, a) TEXT_COLOR = {r, g, b, a} end
function drawFilledRect(x, y, w, h, r, g, b, a)
    hit("drawFilledRect")
    table.insert(RECTS, {x = x, y = y, w = w, h = h, color = {r, g, b, a}})
end
function renderText(x, y, size, text)
    table.insert(DRAWN, text)
    table.insert(RENDERED, {x = x, y = y, size = size, text = text, color = TEXT_COLOR, align = TEXT_ALIGN})
end
function getTextWidth(size, text) return size * #text * 0.5 end
-- "r,g,b,a" of a color table, rounded, for comparing
function rgba(c) return string.format("%g,%g,%g,%g", c[1], c[2], c[3], c[4]) end
Overlay = {}
Overlay.__index = Overlay
function Overlay.new(filename, x, y, w, h) return setmetatable({filename = filename, created = {x, y, w, h}}, Overlay) end
function Overlay:setColor(r, g, b, a) self.color = {r, g, b, a} end
function Overlay:setDimension(w, h) self.w, self.h = w, h end
function Overlay:setPosition(x, y) self.x, self.y = x, y end
function Overlay:render()
    hit("overlayRender")
    table.insert(OVERLAYS, {filename = self.filename, x = self.x, y = self.y, w = self.w, h = self.h, color = self.color})
end
function Overlay:delete() self.deleted = true end

-- input: the actions come from modDesc.xml (INPUT_ACTIONS is set by the test)
g_inputBinding = {
    lastInputMode = 1,
    registerActionEvent = function(self, action, target, callback)
        table.insert(EVENTS, {action = action, target = target, callback = callback})
        return true, #EVENTS
    end,
    setActionEventTextVisibility = function(self, eventId, isVisible) EVENTS[eventId].textVisible = isVisible end,
}
GS_INPUT_HELP_MODE_KEYBOARD, GS_INPUT_HELP_MODE_GAMEPAD = 1, 2
-- runs the action event registered last, as the game does on the key press
function fireSearchAction() local event = EVENTS[#EVENTS]; event.callback(event.target) end
function addModEventListener(listener) table.insert(LISTENERS, listener) end
function addConsoleCommand(name, description, functionName, target) CONSOLE[name] = {functionName = functionName, target = target} end
function removeConsoleCommand(name) CONSOLE[name] = nil end

g_i18n = {
    getText = function(self, key)
        local text = TEXTS[key]
        if text == nil then error("text '" .. tostring(key) .. "' is not in translations/translation_en.xml") end
        return text
    end,
    getPower = function(self, kw) return kw * 1.36 end,
    formatMoney = function(self, value) return string.format("$%d", value) end,
}

-- store
StoreSpecies = {VEHICLE = 1, PLACEABLE = 2, HANDTOOL = 3}
STORE_ITEMS, CATEGORIES, BRANDS, FILL_TYPES = {}, {}, {}, {}
local function specType(name)
    return {getValueFunc = function(storeItem, realItem, configurations, saleItem, returnValues, returnRange)
        if not (returnValues and returnRange) then error("spec function called without returnValues / returnRange") end
        local value = storeItem.specs[name]
        if type(value) == "table" then return value[1], value[2] end
        return value
    end}
end
local specTypes = {power = specType("power"), weight = specType("weight"), capacity = specType("capacity")}
g_storeManager = {
    getItems = function() return STORE_ITEMS end,
    getCategoryByName = function(self, name) return CATEGORIES[name] end,
    getSpecTypeByName = function(self, name) return specTypes[name] end,
    getIsItemUnlocked = function(self, storeItem) return not storeItem.locked end,
    getItemByXMLFilename = function(self, filename)
        for _, storeItem in ipairs(STORE_ITEMS) do if storeItem.xmlFilename == filename then return storeItem end end
    end,
}
StoreItemUtil = {loadSpecsFromXML = function(storeItem) hit("loadSpecs"); storeItem.specs = storeItem.lazySpecs end}
g_brandManager = {getBrandByIndex = function(self, index) return BRANDS[index] end}
g_modManager = {nameToMod = {}}
g_shopController = {makeDisplayItem = function(self, storeItem) hit("makeDisplayItem"); return {storeItem = storeItem} end}
FillType = {UNKNOWN = 1}
g_fillTypeManager = {
    getFillTypes = function() return FILL_TYPES end,
    getFillTypeByIndex = function(self, index) return FILL_TYPES[index] end,
    getFillTypeNameByIndex = function(self, index) return FILL_TYPES[index] ~= nil and FILL_TYPES[index].name or nil end,
    getFillTypeByName = function(self, name)
        for _, fillType in ipairs(FILL_TYPES) do if fillType.name == name then return fillType end end
    end,
}

-- world
NODES, HIDDEN_NODES, MAP_HOTSPOTS = {}, {}, {}
function getWorldTranslation(node) local p = NODES[node]; return p[1], p[2], p[3] end
function entityExists(node) return NODES[node] ~= nil end
function getVisibility(node) return not HIDDEN_NODES[node] end
VehiclePropertyState = {OWNED = 1, LEASED = 2, SHOP_CONFIG = 3}
FarmManager = {SPECTATOR_FARM_ID = 0}
FarmlandManager = {NO_OWNER_FARM_ID = 0}
AccessHandler = {EVERYONE = 0}
MissionStatus = {CREATED = 1, RUNNING = 2, FINISHED = 3}
FruitType = {UNKNOWN = 0}
gameClass("Bale")
gameClass("MapHotspot", {"delete",
    getClickCircle = function() return {} end,
    setWorldPosition = function(self, x, z) self.worldX, self.worldZ = x, z end,
    getWorldPosition = function(self) return self.worldX, self.worldZ end,
    getIsVisible = function(self) return self.visible ~= false end})
MapHotspot.CATEGORY_OTHER = 9
MapHotspot.new = function(mt) return setmetatable({}, mt) end
g_currentMission = {
    missionInfo = {},
    getFarmId = function() return 1 end,
    getMoney = function() return 75000 end,
    addMapHotspot = function(self, hotspot) table.insert(MAP_HOTSPOTS, hotspot) end,
    removeMapHotspot = function(self, hotspot)
        for i, other in ipairs(MAP_HOTSPOTS) do if other == hotspot then table.remove(MAP_HOTSPOTS, i); break end end
    end,
    setMapTargetHotspot = function(self, hotspot) MAP_TARGET = hotspot end,
}
g_farmlandManager = {getFarmlands = function() return {} end, getFarmlandOwner = function() return 0 end,
    getFarmlandAtWorldPosition = function() return nil end}
g_fieldManager = {fields = {}}

-- the game classes the mod hooks
gameClass("Gui", {"update", "draw", "mouseEvent"})
gameClass("HelpLineManager", {loadMapData = function() hit("HelpLineManager.loadMapData"); return true end,
    loadFromXML = function(self, filename) HELP_LOADED = filename end})
gameClass("ShopMenu", {"update", "assignMenuButtonInfo", "updateButtonsPanel",
    pushDetail = function(self, frame) hit("ShopMenu.pushDetail"); self.currentPage = frame end,
    popDetail = function(self) hit("ShopMenu.popDetail"); self.currentPage = self.tilesPage end})
gameClass("InGameMenu", {"assignMenuButtonInfo", goToPage = function(self, page) self.wentToPage = page end})
gameClass("ShopItemsFrame", {"resetListSelection",
    setDisplayItems = function(self, items, ...) hit("ShopItemsFrame.setDisplayItems"); self.shown = items; self.shownArgs = {...} end,
    setCategory = function(self, name, title) self.categoryName, self.categoryTitle = name, title end})
gameClass("ShopCategoriesFrame")
gameClass("ConstructionScreen", {"rebuildData", "update", "registerMenuActionEvents", "updateMenuState"})
-- the controls page: sections and rows come from self.sections = {{title, rows = {{name, keys}}}}
gameClass("InGameMenuSettingsFrame", {"update", "setupControlsView",
    getNumberOfSections = function(self, list) return #self.sections end,
    getNumberOfItemsInSection = function(self, list, section) return #self.sections[section].rows end,
    getTitleForSectionHeader = function(self, list, section) return self.sections[section].title end,
    populateCellForItemInSection = function(self, list, section, index, cell)
        local row = self.sections[section].rows[index]
        cell.elements[1]:setText(row[1])
        cell.elements[2]:setText(row[2])
    end})
gameClass("PlayerInputComponent", {"registerGlobalPlayerActionEvents"})
gameClass("IngameMapElement", {"draw", "update", "registerActionEvents",
    mouseEvent = function() hit("IngameMapElement.mouseEvent"); return "game" end,
    getIsActive = function() return true end,
    panToHotspot = function(self, hotspot) self.pannedTo = hotspot end})

-- what parseQuery made of a text, as one line: "w[fendt] f[power>200,price<=50000] x[mod]"
function parsed(text)
    local query = Searchables.parseQuery(text)
    local filters = {}
    for i, f in ipairs(query.filters) do
        filters[i] = f.kind .. (f.min ~= nil and ((f.minStrict and ">" or ">=") .. tostring(f.min)) or "")
            .. (f.max ~= nil and ((f.maxStrict and "<" or "<=") .. tostring(f.max)) or "")
    end
    return string.format("w[%s] f[%s] x[%s]", table.concat(query.words, ","), table.concat(filters, ","), table.concat(query.excludes, ","))
end
'''

# ------------------------------------------------------------------------------------------------ a small shop (Lua)
STORE = r'''
local function fillType(name, title, extra)
    local t = extra or {}
    t.name, t.title, t.index = name, title, #FILL_TYPES + 1
    table.insert(FILL_TYPES, t)
    FillType[name] = t.index
end
FILL_TYPES[1] = {name = "UNKNOWN", title = "Unknown", index = 1, showOnPriceTable = false}
fillType("WHEAT", "Wheat"); fillType("WOOL", "Wool"); fillType("DIESEL", "Diesel", {showOnPriceTable = false})
fillType("FLOUR", "Flour"); fillType("PEA", "Peas"); fillType("LIME", "Lime"); fillType("STRAW", "Straw"); fillType("BREAD", "Bread")
fillType("ELECTRICCHARGE", "Electric charge", {showOnPriceTable = false}); fillType("METHANE", "Methane")

BRANDS = {{title = "Fendt"}, {title = "Krone"}}
CATEGORIES = {TRACTORSL = {title = "Large Tractors"}, TRAILERS = {title = "Trailers"}, SILOS = {title = "Silos"},
    HARVESTERS = {title = "Harvesters"}}
g_modManager.nameToMod.FS25_Pack = {title = "Super Pack", author = "Jane Modder"}

ITEM = {}
local V, P, H = StoreSpecies.VEHICLE, StoreSpecies.PLACEABLE, StoreSpecies.HANDTOOL
local function item(key, t)
    t.xmlFilename = key .. ".xml"
    if t.showInStore == nil then t.showInStore = true end
    ITEM[key] = t
    table.insert(STORE_ITEMS, t)
end
item("fendt724", {name = "724 Vario", species = V, brandIndex = 1, categoryName = "TRACTORSL", price = 250000,
    specs = {power = {150, 237}, weight = 9.5, maxSpeed = 50}})
item("fendt1050", {name = "1050 Vario", species = V, brandIndex = 1, categoryName = "TRACTORSL", price = 450000,
    specs = {power = 517, weight = 14, maxSpeed = 60}})
item("former", {name = "Fendt Former", species = V, brandIndex = 1, categoryName = "TEDDERS", price = 30000,
    specs = {workingWidth = {width = 12.5, minWidth = 10}, neededPower = {base = 60}, speedLimit = 20}})
item("trailer", {name = "TX 560", species = V, brandIndex = 2, categoryNames = {"TRAILERS"}, price = 60000,
    specs = {capacity = {30000, 56000}}, isMod = true, customEnvironment = "FS25_Pack"})
item("x9", {name = "X9 1100", species = V, categoryName = "HARVESTERS", price = 900000, specs = {power = 700}})
item("broken", {name = "Broken Plow", species = V, price = 10000})                       -- its specs can't be read
item("lazy", {name = "Lazy Loader", species = V, price = 20000, lazySpecs = {power = 100}})  -- specs read on demand
item("chainsaw", {name = "Chainsaw", species = H, price = 500})
item("hidden", {name = "Hidden Fendt", species = V, price = 1, showInStore = false})
item("bundle", {name = "Fendt Bundle", species = V, price = 1, isBundleItem = true})
item("locked", {name = "Locked Fendt", species = V, price = 1, locked = true})
item("silo", {name = "Grain Silo", species = P, categoryName = "SILOS", price = 45000, functions = {"Keeps your harvest dry"},
    specs = {}, brush = {category = {title = "Buildings"}, tab = {title = "Storage"}}})
item("bakery", {name = "Bakery", species = P, price = 80000,
    specs = {prodPointInputFillTypes = {FLOUR = true}, prodPointOutputFillTypes = {"BREAD"}}})
item("cannery", {name = "Cannery", species = P, price = 120000, lazySpecs = {prodPointInputFillTypes = {FillType.PEA}}})
'''

# ------------------------------------------------------------------------------------------------ a small farm (Lua)
# Farm 1 is ours, the camera is at 0,0. Needs STORE.
WORLD = r'''
local nextNode = 100
local function node(x, z) nextNode = nextNode + 1; NODES[nextNode] = {x, 0, z}; return nextNode end
NODES[900] = {0, 0, 0}
g_cameraManager = {getActiveCamera = function() return 900 end}

local function vehicle(t)
    t.rootNode = node(t.x, t.z)
    t.propertyState = t.propertyState or VehiclePropertyState.OWNED
    t.getOwnerFarmId = function() return t.farm or 1 end
    if t.fullName ~= nil then t.getFullName = function() return t.fullName end end
    if t.fill ~= nil then   -- {fill type, liters, capacity}
        t.getFillUnitFillType = function() return t.fill[1] end
        t.getFillUnitFillLevel = function() return t.fill[2] end
        t.getFillUnitCapacity = function() return t.fill[3] end
    end
    if t.isMotorized then
        t.getConsumerFillUnitIndex = function(self, fillTypeIndex) return fillTypeIndex == FillType.DIESEL and 1 or nil end
        t.getDamageAmount = function() return t.damage or 0 end
        t.getDirtAmount = function() return t.dirt or 0 end
        t.getIsAIActive = function() return t.helper == true end
        t.getIsMotorStarted = function() return t.helper == true end
    end
    return t
end
VEHICLE = {
    tractor = vehicle({fullName = "Fendt 724 Vario", typeName = "tractor", configFileName = "fendt724.xml", x = 100, z = 0,
        isMotorized = true, fill = {FillType.DIESEL, 40, 400}, damage = 0.5, dirt = 0.1,
        spec_licensePlates = {licensePlateData = {characters = {"A", "B", "-", "1", "2", "3"}}}}),
    harvester = vehicle({fullName = "John Deere X9", typeName = "combineDrivable", configFileName = "x9.xml", x = 300, z = 400,
        isMotorized = true, fill = {FillType.DIESEL, 800, 1000}, helper = true, propertyState = VehiclePropertyState.LEASED}),
    theirs = vehicle({fullName = "Fendt 900 Neighbor", typeName = "tractor", x = 5, z = 5, farm = 2}),
    preview = vehicle({fullName = "Fendt Shop Preview", typeName = "tractor", x = 6, z = 6, propertyState = VehiclePropertyState.SHOP_CONFIG}),
    woolBig = vehicle({isPallet = true, typeName = "pallet", spec_pallet = {fillUnitIndex = 1}, fill = {FillType.WOOL, 1500, 2000}, x = 20, z = 0}),
    woolSmall = vehicle({isPallet = true, typeName = "pallet", spec_pallet = {fillUnitIndex = 1}, fill = {FillType.WOOL, 500, 2000}, x = 10, z = 0}),
    limeBag = vehicle({typeName = "bigBag", spec_bigBag = {fillUnitIndex = 1}, fill = {FillType.LIME, 1000, 1000}, x = 30, z = 0}),
    emptyPallet = vehicle({typeName = "treeSaplingPallet", x = 40, z = 0}),
    theirPallet = vehicle({isPallet = true, typeName = "pallet", fill = {FillType.WOOL, 900, 2000}, x = 1, z = 1, farm = 2}),
}
g_currentMission.vehicleSystem = {vehicles = {VEHICLE.tractor, VEHICLE.harvester, VEHICLE.theirs, VEHICLE.preview, VEHICLE.woolBig,
    VEHICLE.woolSmall, VEHICLE.limeBag, VEHICLE.emptyPallet, VEHICLE.theirPallet}}

local function bale(x, z, liters, extra)
    local b = Bale.new(extra or {})
    b.nodeId = node(x, z)
    b.getOwnerFarmId = function() return 1 end
    b.getFillType = function() return FillType.STRAW end
    b.getFillLevel = function() return liters end
    return b
end
BALE = {round = bale(-100, 10, 4000, {isRoundbale = true}), hiddenInStorage = bale(0, 60, 4000)}
HIDDEN_NODES[BALE.hiddenInStorage.nodeId] = true
g_currentMission.itemSystem = {itemsToSave = {[BALE.round] = true, [BALE.hiddenInStorage] = true, [{notABale = true}] = true}}
g_currentMission.economyManager = {getPricePerLiter = function(self, fillTypeIndex)
    return ({[FillType.WOOL] = 1, [FillType.STRAW] = 0.1, [FillType.LIME] = 0.2})[fillTypeIndex] or 0
end}

local function placeable(name, typeName, x, z, farm, extra)
    local p = extra or {}
    p.typeName = typeName
    p.rootNode = node(x, z)
    p.getOwnerFarmId = function() return farm end
    p.getName = function() return name end
    return p
end
PLACEABLE = {
    silo = placeable("Grain Silo", "silo", 500, 0, 1, {storeItem = ITEM.silo}),
    barn = placeable("Cow Barn", "cowHusbandry", 600, 0, 1, {spec_husbandryAnimals = {},
        getNumOfAnimals = function() return 12 end,
        getConditionInfos = function() return {{title = "Water", ratio = 0.1}, {title = "Straw", ratio = 0.9},
            {title = "Cleanliness", ratio = 0.9, invertedBar = true}} end,
        getFoodInfos = function() return {{title = "Hay", ratio = 0.5}} end}),
    bakery = placeable("Bakery", "productionPoint", 700, 0, 1, {spec_productionPoint = {productionPoint = {
        productions = {{inputs = {{type = FillType.FLOUR, amount = 10}}, outputs = {{type = FillType.BREAD, amount = 5}}}},
        storage = {getFillLevel = function(self, i) return i == FillType.BREAD and 990 or 0 end,
            getCapacity = function() return 1000 end}}}}),
    elevator = placeable("Grain Elevator", "sellingStation", 800, 0, AccessHandler.EVERYONE),
    plant = placeable("Ready Mix Plant", "decoration", 850, 0, 1),
    theirs = placeable("Neighbor Shed", "shed", 2, 2, 2),
}
g_currentMission.placeableSystem = {placeables = {PLACEABLE.silo, PLACEABLE.barn, PLACEABLE.bakery, PLACEABLE.elevator,
    PLACEABLE.plant, PLACEABLE.theirs}}

local function station(name, x, z, prices, extra)
    local s = extra or {}
    if s.isSellingPoint == nil then s.isSellingPoint = true end
    s.rootNode = node(x, z)
    s.acceptedFillTypes = {}
    for fillTypeIndex in pairs(prices) do s.acceptedFillTypes[fillTypeIndex] = true end
    s.getEffectiveFillTypePrice = function(self, fillTypeIndex) return prices[fillTypeIndex] end
    s.getName = function() return name end
    return s
end
local function storage(farm, levels, owner)
    return {getOwnerFarmId = function() return farm end, getFillLevels = function() return levels end,
        unloadingStations = {[{}] = {owningPlaceable = owner}}}
end
g_currentMission.storageSystem = {
    getUnloadingStations = function() return {
        station("Grain Elevator", 800, 0, {[FillType.WHEAT] = 0.25, [FillType.WOOL] = 1.5}),
        station("Mill", 0, 900, {[FillType.WHEAT] = 0.5}),
        station("Secret Buyer", 0, 1, {[FillType.WHEAT] = 9}, {hideFromPricesMenu = true}),
        station("Farm Silo Unloading", 0, 2, {[FillType.WHEAT] = 9}, {isSellingPoint = false}),
    } end,
    getStorages = function() return {
        storage(1, {[FillType.WHEAT] = 25000, [FillType.WOOL] = 0.2}, PLACEABLE.silo),
        storage(2, {[FillType.WHEAT] = 99000}, PLACEABLE.theirs),
    } end,
}

-- land: 5 is ours with a field, 12 and 178 are for sale with a field, 44 is for sale without one, 1780 is the neighbor's
local function farmland(id, x, z, owner, extra)
    local f = extra or {}
    f.id, f.xWorldPos, f.zWorldPos, f.owner = id, x, z, owner
    return f
end
FARMLAND = {
    [5] = farmland(5, -100, 0, 1, {name = "5", price = 50000, areaInHa = 3.4}),
    [12] = farmland(12, -500, 0, 0, {name = "12", price = 80000, areaInHa = 6.4, npcIndex = 3}),
    [178] = farmland(178, -500, 500, 0, {price = 120000, areaInHa = 4.2, getNPC = function() return {title = "Miller"} end}),
    [44] = farmland(44, -900, 0, 0, {price = 250000, areaInHa = 2.2}),
    [1780] = farmland(1780, -900, 500, 2, {name = "", price = 90000, areaInHa = 3.3}),
    [9] = farmland(9, 0, 5000, 0, {showOnFarmlandsScreen = false}),
}
g_npcManager = {getNPCByIndex = function(self, index) return index == 3 and {title = "Huber"} or nil end}
g_farmlandManager = {
    getFarmlands = function() return FARMLAND end,
    getFarmlandOwner = function(self, id) return FARMLAND[id].owner end,
    getFarmlandAtWorldPosition = function(self, x, z)
        for _, f in pairs(FARMLAND) do
            if math.abs(x - f.xWorldPos) < 50 and math.abs(z - f.zWorldPos) < 50 then return f end
        end
    end,
}
FIELD = {
    [5] = {farmland = FARMLAND[5], posX = -100, posZ = 0, areaHa = 3.2, getName = function() return "5" end, getId = function() return 5 end},
    [12] = {farmland = FARMLAND[12], posX = -500, posZ = 0, areaHa = 6.1, name = "12"},
    [178] = {farmland = FARMLAND[178], posX = -500, posZ = 500, areaHa = 4, getId = function() return 178 end},
}
g_fieldManager = {fields = {FIELD[5], FIELD[12], FIELD[178], {name = "no position"}},
    farmlandIdFieldMapping = {[5] = FIELD[5], [12] = FIELD[12], [178] = FIELD[178]}}
-- the ground at each field's center
FIELD_STATES = {
    ["-100:0"] = {isValid = true, fruitTypeIndex = 1, growthState = 5, limeLevel = 0, sprayLevel = 1, plowLevel = 1},
    ["-500:0"] = {isValid = true, fruitTypeIndex = 1, growthState = 2, limeLevel = 1, sprayLevel = 0, plowLevel = 1},
    ["-500:500"] = {isValid = false},
}
FieldState = {new = function()
    return {update = function(self, x, z)
        for key, value in pairs(FIELD_STATES[x .. ":" .. z] or {}) do self[key] = value end
    end}
end}
g_fruitTypeManager = {getFruitTypeByIndex = function(self, index)
    return index == 1 and {name = "WHEAT", fillType = {title = "Wheat"}, minHarvestingGrowthState = 5, maxHarvestingGrowthState = 6,
        witheredState = 8, cutStates = {[7] = true}} or nil
end}

local function mission(title, field, reward, extra)
    local m = extra or {}
    m.title = title
    m.getField = function() return field end
    m.getReward = function() return reward end
    return m
end
g_missionManager = {getMissions = function() return {
    mission("Harvesting", FIELD[12], 5000, {status = MissionStatus.CREATED, type = {name = "harvestMission"},
        getNPC = function() return {title = "Huber"} end}),
    mission("Fertilizing", FIELD[178], 3000, {status = MissionStatus.RUNNING, farmId = 1, getIsInProgress = function() return true end}),
    mission("Plowing", FIELD[5], 1000, {status = MissionStatus.RUNNING, farmId = 2, getIsInProgress = function() return true end}),
    mission("Mowing", FIELD[5], 2000, {status = MissionStatus.FINISHED, farmId = 1, getIsInProgress = function() return false end}),
} end}

-- names of what a map search finds, nearest first
function found(text) return names(WheresMyStuff.runSearch(text, 1)) end
'''

# ------------------------------------------------------------------------------------------------ fake screens (Lua)
SCREENS = r'''
-- the shop: a view with the Balance panel somewhere inside, a tile page (open) and the items frame
function makeShop()
    local balance = El.new({profile = "fs25_shopMoneyBoxBg", absPosition = {0.8, 0.9}, absSize = {0.15, 0.05}})
    local view = El.new({elements = {El.new({profile = "fs25_shopHeader", elements = {El.new({profile = "fs25_other"}), balance}})}})
    local frame = ShopItemsFrame.new({name = "items"})
    local tiles = ShopCategoriesFrame.new({name = "tiles"})
    local menu = ShopMenu.new({name = "shop", currentPage = tiles, tilesPage = tiles, currentPageId = 1, pageShopItemDetails = frame,
        customButtonEvents = {}, buttonsPanel = El.new({absPosition = {0.1, 0.02}, absSize = {0.8, 0.04}})})
    g_gui.screens[ShopMenu] = view
    g_shopMenu = menu
    ShopMenu.update(menu, 16)
    return menu, frame, view, balance
end
function typeInto(box, text) box.input:setText(text) end
'''


# ------------------------------------------------------------------------------------------------ the test harness
class Xml:
    """The few XML functions of the engine the mod uses (recent searches, the search box layout)."""

    def __init__(self):
        self.files, self.next = {}, 1

    def add(self, root, path):
        self.files[self.next] = (root, path)
        self.next += 1
        return self.next - 1

    def load(self, name, path, *_):
        try:
            return self.add(ET.parse(path).getroot(), path)
        except (OSError, ET.ParseError):
            return 0

    @staticmethod
    def parse_key(key):
        key, _, attr = key.partition("#")
        parts = []
        for part in key.split("."):
            m = re.match(r"(\w+)\((\d+)\)$", part)
            parts.append((m.group(1), int(m.group(2))) if m else (part, 0))
        return parts, attr or None

    def find(self, handle, key, create=False):
        parts, attr = self.parse_key(key)
        node = self.files[handle][0]
        if parts[0][0] != node.tag:
            return None, attr
        for tag, index in parts[1:]:
            children = [c for c in node if c.tag == tag]
            while create and len(children) <= index:
                children.append(ET.SubElement(node, tag))
            if index >= len(children):
                return None, attr
            node = children[index]
        return node, attr

    def has(self, handle, key):
        node, attr = self.find(handle, key)
        return node is not None and (attr is None or node.get(attr) is not None)

    def get(self, handle, key):
        node, attr = self.find(handle, key)
        return None if node is None else node.get(attr)

    def set(self, handle, key, value):
        node, attr = self.find(handle, key, create=True)
        node.set(attr, value)

    def save(self, handle):
        ET.ElementTree(self.files[handle][0]).write(self.files[handle][1], encoding="utf-8")


class Env:
    """One Lua state with the engine stubs; by default with the mod's scripts loaded.
    without: game globals that are missing (nil) when the scripts load. parts: STORE / WORLD / SCREENS to run after."""
    count = 0

    def __init__(self, *parts, without=(), load=True, before=""):
        Env.count += 1
        self.profile = os.path.join(TMP, "profile%d" % Env.count).replace("\\", "/") + "/"
        self.lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        self.xml = xml = Xml()
        G = self.lua.globals()
        G.pyLower = lambda s: s.lower()
        G.pyLen = len
        G.pyXmlNodes = self.xml_nodes
        G.TEXTS = self.lua.table_from(TEXTS)
        G.InputAction = self.lua.table_from({name: name for name in ACTIONS})
        G.g_currentModDirectory = ROOT.replace("\\", "/") + "/"
        G.getUserProfileAppPath = lambda: self.profile
        G.createFolder = lambda path: os.makedirs(path, exist_ok=True)
        G.fileExists = os.path.exists
        G.loadXMLFile = xml.load
        G.createXMLFile = lambda name, path, root: xml.add(ET.Element(root), path)
        G.hasXMLProperty = xml.has
        G.getXMLString = xml.get
        G.setXMLString = xml.set
        G.saveXMLFile = xml.save
        G.delete = lambda handle: xml.files.pop(handle, None) and None
        self.lua.execute(STUBS)
        self.lua.execute(before)
        for name in without:
            G[name] = None
        if load:
            self.load_scripts()
        for part in parts:
            self.lua.execute(part)

    def xml_nodes(self, handle):
        def convert(e):
            return self.lua.table_from({"tag": e.tag, "attrs": self.lua.table_from(dict(e.attrib)),
                                        "children": self.lua.table_from([convert(c) for c in e])})
        return self.lua.table_from([convert(c) for c in self.xml.files[handle][0]])

    def load_scripts(self):
        run = self.lua.eval("function(source, name) local chunk, err = loadstring(source, name); "
                            "if chunk == nil then error(err, 0) end; chunk() end")
        for script in SCRIPTS:
            run(CONTINUE_RE.sub("do end", read(script)), "@" + script)

    def run(self, code):
        return self.lua.execute(code)


TESTS = []


def test(func):
    TESTS.append(func)
    return func


def check(actual, expected, what):
    if actual != expected:
        raise AssertionError("%s: expected <%s>, got <%s>" % (what, expected, actual))


# ================================================================================================ 1. search logic
@test
def test_query_words_and_filters():
    """What a typed search turns into: words, spec filters (kind, comparison, range, unit) and excluded words."""
    env = Env()
    # (typed text, what parseQuery makes of it, the requirements that case checks)
    cases = [
        ("Fendt  700", "w[fendt,700] f[] x[]", "QRY-001 QRY-018"),       # words are lowercased, plain numbers stay words
        ("hp>200", "w[] f[power>200] x[]", "QRY-010 QRY-012"),
        ("hp>=200", "w[] f[power>=200] x[]", "QRY-012"),
        ("hp<200", "w[] f[power<200] x[]", "QRY-012"),
        ("hp<=200", "w[] f[power<=200] x[]", "QRY-012"),
        ("hp=200", "w[] f[power>=200<=200] x[]", "QRY-012"),
        ("hp:200", "w[] f[power>=200<=200] x[]", "QRY-012"),             # a colon after the keyword is skipped
        ("200hp", "w[] f[power>=200<=200] x[]", "QRY-011 QRY-012"),
        ("ps>200", "w[] f[power>200] x[]", "QRY-010"),
        ("200-300hp", "w[] f[power>=200<=300] x[]", "QRY-012"),
        ("hp300-200", "w[] f[power>=200<=300] x[]", "QRY-012"),          # a range typed backwards
        ("needhp<150", "w[] f[neededPower<150] x[]", "QRY-010 QRY-011"),  # not read as "hp"
        ("reqhp<150", "w[] f[neededPower<150] x[]", "QRY-010"),
        ("$<50k", "w[] f[price<50000] x[]", "QRY-010 QRY-020"),
        ("$100k-200k", "w[] f[price>=100000<=200000] x[]", "QRY-012 QRY-020"),
        ("250k$", "w[] f[price>=250000<=250000] x[]", "QRY-011"),         # "$" behind the amount
        ("$144,500", "w[] f[price>=144500<=144500] x[]", "QRY-021"),
        ("$144.500", "w[] f[price>=144500<=144500] x[]", "QRY-022"),      # dot as thousands separator
        ("$1.5m", "w[] f[price>=1500000<=1500000] x[]", "QRY-020 QRY-022"),
        ("price>100000", "w[] f[price>100000] x[]", "QRY-010"),
        ("price>=5k", "w[] f[price>=5000] x[]", "QRY-010 QRY-020"),
        ("width>9", "w[] f[width>9] x[]", "QRY-010"),
        ("6-9m", "w[] f[width>=6<=9] x[]", "QRY-014"),
        ("m>6", "w[m>6] f[] x[]", "QRY-011"),                               # "m" only goes behind an amount
        # the README examples for an exact number and for spaces
        ("width=12", "w[] f[width>=12<=12] x[]", "QRY-012"),
        ("l=30000", "w[] f[capacity>=30000<=30000] x[]", "QRY-014"),
        ("t=10", "w[] f[weight>=10<=10] x[]", "QRY-014"),
        ("6 - 9 m", "w[] f[width>=6<=9] x[]", "QRY-015"),
        ("l>30000", "w[] f[capacity>30000] x[]", "QRY-010 QRY-014"),
        ("cap>=30000", "w[] f[capacity>=30000] x[]", "QRY-010"),
        ("capacity<100", "w[] f[capacity<100] x[]", "QRY-010"),
        ("30000liters", "w[] f[capacity>=30000<=30000] x[]", "QRY-010 QRY-014"),
        ("100-700l", "w[] f[capacity>=100<=700] x[]", "QRY-014"),
        ("t<10", "w[] f[weight<10] x[]", "QRY-010 QRY-014"),
        ("weight>3", "w[] f[weight>3] x[]", "QRY-010"),
        ("kph>50", "w[] f[speed>50] x[]", "QRY-010"),
        ("speed>40", "w[] f[speed>40] x[]", "QRY-010"),
        ("50km/h", "w[] f[speed>=50<=50] x[]", "QRY-010 QRY-011"),
        ("40kmh", "w[] f[speed>=40<=40] x[]", "QRY-011"),
        ("40kph", "w[] f[speed>=40<=40] x[]", "QRY-011"),
        ("kph40", "w[] f[speed>=40<=40] x[]", "QRY-011"),
        ("kmh<=40", "w[] f[speed<=40] x[]", "QRY-011"),                    # not read as "m" (width)
        ("ha>5", "w[] f[area>5] x[]", "QRY-010"),
        ("5ha", "w[] f[area>=5<=5] x[]", "QRY-011"),
        ("fuel<20", "w[] f[fuel<20] x[]", "QRY-010"),
        ("fuel<20%", "w[] f[fuel<20] x[]", "QRY-016"),
        ("damage>30", "w[] f[damage>30] x[]", "QRY-010"),
        ("dirt>50", "w[] f[dirt>50] x[]", "QRY-010"),
        # typed with spaces, other currency signs
        ("hp > 200", "w[] f[power>200] x[]", "QRY-015"),
        ("hp = 200", "w[] f[power>=200<=200] x[]", "QRY-015"),
        ("200 hp", "w[] f[power>=200<=200] x[]", "QRY-015"),
        ("200 - 300 hp", "w[] f[power>=200<=300] x[]", "QRY-015"),
        ("$ 100k - 200k", "w[] f[price>=100000<=200000] x[]", "QRY-015"),
        ("width >= 9", "w[] f[width>=9] x[]", "QRY-015"),
        ("kmh 40", "w[] f[speed>=40<=40] x[]", "QRY-015"),
        ("€<50k", "w[] f[price<50000] x[]", "QRY-016"),
        ("£<50k", "w[] f[price<50000] x[]", "QRY-016"),
        # mixed with words, and words to leave out
        ("fendt hp>300 $<400k", "w[fendt] f[power>300,price<400000] x[]", "QRY-019"),
        ("Tractor -MOD", "w[tractor] f[] x[mod]", "QRY-003 QRY-019"),
        ("for sale $<100k ha>5", "w[for,sale] f[price<100000,area>5] x[]", "QRY-019"),
        ("-5", "w[-5] f[] x[]", "QRY-003"),                                 # a dash before a digit leaves nothing out
        ("-.5", "w[-.5] f[] x[]", "QRY-003"),
        ("- mod", "w[mod] f[] x[]", "QRY-003"),                             # a dash alone is no word
        # half-typed filters are ignored, not searched as words
        ("fendt hp", "w[fendt] f[] x[]", "QRY-018"),
        ("fendt hp>", "w[fendt] f[] x[]", "QRY-018"),
        ("fendt $", "w[fendt] f[] x[]", "QRY-018"),
        ("fendt 200-", "w[fendt] f[] x[]", "QRY-018"),
        ("fendt width>", "w[fendt] f[] x[]", "QRY-018"),
        # fuel, damage and dirt are also plain search words
        ("fuel damage dirt", "w[fuel,damage,dirt] f[] x[]", "QRY-018"),
        # one-letter units (t, l, m) are in model names too: a filter only with a comparison or a range
        ("t7", "w[t7] f[] x[]", "QRY-014"),
        ("New Holland T7", "w[new,holland,t7] f[] x[]", "QRY-014"),
        ("john deere 6m", "w[john,deere,6m] f[] x[]", "QRY-014"),
        ("12m", "w[12m] f[] x[]", "QRY-014"),
        ("30000l", "w[30000l] f[] x[]", "QRY-014"),
        ("10t", "w[10t] f[] x[]", "QRY-014"),
        ("t:7", "w[t:7] f[] x[]", "QRY-014"),
        ("fendt 700 l", "w[fendt,700] f[] x[]", "QRY-015 QRY-018"),       # not glued to "700l"; a lone unit is ignored
        ("claas t 560", "w[claas,560] f[] x[]", "QRY-015"),
        ("l 538", "w[538] f[] x[]", "QRY-015"),
        ("12 m", "w[12,m] f[] x[]", "QRY-015"),
        ("t>7", "w[] f[weight>7] x[]", "QRY-014"),
        (">7t", "w[] f[weight>7] x[]", "QRY-014"),
        ("> 7 t", "w[] f[weight>7] x[]", "QRY-015"),
        ("t=7", "w[] f[weight>=7<=7] x[]", "QRY-014"),
        ("7-9t", "w[] f[weight>=7<=9] x[]", "QRY-014"),
        ("t7-9", "w[] f[weight>=7<=9] x[]", "QRY-014"),
        ("5-10 t", "w[] f[weight>=5<=10] x[]", "QRY-015"),
        ("t 5-10", "w[] f[weight>=5<=10] x[]", "QRY-015"),
        ("6-9 m", "w[] f[width>=6<=9] x[]", "QRY-015"),
        ("l <= 700", "w[] f[capacity<=700] x[]", "QRY-015"),
        ("fendt t>", "w[fendt] f[] x[]", "QRY-018"),                       # half-typed, still ignored
        ("fendt t7-", "w[fendt] f[] x[]", "QRY-018"),
        ("fendt t", "w[fendt] f[] x[]", "QRY-018"),
        # "$" is no letter and multi-letter units keep working without a comparison
        ("$250k", "w[] f[price>=250000<=250000] x[]", "QRY-014"),
        ("$ 250k", "w[] f[price>=250000<=250000] x[]", "QRY-015"),
        ("$<1.5 m", "w[] f[price<1500000] x[]", "QRY-015 QRY-020"),
        ("250hp", "w[] f[power>=250<=250] x[]", "QRY-014"),
        ("300ps", "w[] f[power>=300<=300] x[]", "QRY-014"),
        ("hp 200", "w[] f[power>=200<=200] x[]", "QRY-015"),
        ("cap 20000-40000", "w[] f[capacity>=20000<=40000] x[]", "QRY-015"),
        ("weight 5-8", "w[] f[weight>=5<=8] x[]", "QRY-015"),
        ("50 km/h", "w[] f[speed>=50<=50] x[]", "QRY-015"),
        ("trailer l>30000 affordable", "w[trailer] f[capacity>30000,price<=75000] x[]", "QRY-017 QRY-019"),
        # decimal comma
        ("width>4,5", "w[] f[width>4.5] x[]", "QRY-021"),
        ("$<1,5k", "w[] f[price<1500] x[]", "QRY-021"),
        # what the farm can pay (g_currentMission:getMoney() is 75000 in the stubs)
        ("affordable", "w[] f[price<=75000] x[]", "QRY-017"),
    ]
    for text, expected, ids in cases:
        check(env.lua.globals().parsed(text), expected, "%s parseQuery(%r)" % (ids, text))
    env.run('''
        -- mph is turned into the km/h the game stores
        local filter = Searchables.parseQuery("mph>30").filters[1]
        eq(filter.kind, "speed", "QRY-013 mph kind"); near(filter.min, 48.28032, "QRY-013 30 mph in km/h"); eq(filter.minStrict, true, "QRY-013 QRY-012 mph strict")
        near(Searchables.parseQuery("30mph").filters[1].max, 48.28032, "QRY-013 QRY-011 mph behind the amount")
        eq(Searchables.isQueryEmpty(Searchables.parseQuery("  ")), true, "QRY-004 blank text is an empty query")
        eq(Searchables.isQueryEmpty(Searchables.parseQuery("fendt hp>")), false, "QRY-004 a word is not an empty query")
        eq(Searchables.isQueryEmpty(Searchables.parseQuery("hp>200")), false, "QRY-004 a filter is not an empty query")
        eq(Searchables.isQueryEmpty(Searchables.parseQuery("-mod")), false, "QRY-004 a left-out word is not an empty query")
        -- the word for affordable in the player's language
        TEXTS.searchables_affordable = "bezahlbar"
        eq(parsed("Bezahlbar"), "w[] f[price<=75000] x[]", "QRY-017 the translated word")
        -- no money known (no mission): "affordable" is no filter and no word
        g_currentMission = nil
        eq(parsed("affordable"), "w[affordable] f[] x[]", "QRY-017 affordable without a mission")
    ''')


@test
def test_parse_amount():
    """Typed amounts: thousands separators, decimal comma, k and m."""
    env = Env()
    env.run('''
        local cases = {{"144,500", 144500, "QRY-021"}, {"50k", 50000, "QRY-020"}, {"1.5m", 1500000, "QRY-020 QRY-022"},
            {"144.500", 144500, "QRY-022"}, {"1.234.567", 1234567, "QRY-022"}, {"1.5", 1.5, "QRY-022"}, {"0", 0, "QRY-020"},
            {"250", 250, "QRY-020"},
            -- a comma before exactly three digits is a thousands separator, any other a decimal comma
            {"1,500", 1500, "QRY-021"}, {"4,5", 4.5, "QRY-021"}, {"1,5k", 1500, "QRY-021"}, {"1,50", 1.5, "QRY-021"},
            {"1,2345", 1.2345, "QRY-021"}, {"1,500.5", 1500.5, "QRY-021 QRY-022"}, {"12,5m", 12500000, "QRY-021 QRY-020"}}
        for _, case in ipairs(cases) do eq(Searchables.parseAmount(case[1]), case[2], case[3] .. " parseAmount " .. case[1]) end
        for _, text in ipairs({"", "abc", "12x", "k", "-5", "1..2"}) do
            eq(Searchables.parseAmount(text), nil, "QRY-023 parseAmount '" .. text .. "'")
        end
        eq(Searchables.parseAmount(nil), nil, "QRY-023 parseAmount nil")
    ''')


@test
def test_text_matching():
    """Every word must be in the text, excluded words must not; matching is plain text, not a Lua pattern."""
    env = Env()
    env.run('''
        local function matches(text, search) return Searchables.matchesQueryText(text, Searchables.parseQuery(search)) end
        eq(matches("fendt 724 vario\\nlarge tractors", "vario FENDT"), true, "QRY-002 all words, any order, any case")
        eq(matches("fendt 724 vario", "fendt 900"), false, "QRY-002 one word missing")
        eq(matches("fendt 724 vario\\nmod", "fendt -mod"), false, "QRY-003 excluded word present")
        eq(matches("fendt 724 vario", "fendt -mod"), true, "QRY-003 excluded word absent")
        eq(matches("fendt 724 vario", "-mod"), true, "QRY-003 only an exclude")
        eq(matches("tx 560 (blue)", "(blue)"), true, "QRY-002 pattern characters are plain text")
        eq(matches("tx 560", "5.0"), false, "QRY-002 a dot is not a wildcard")
        eq(table.concat(Searchables.getSearchWords("  John   DEERE 6R "), ","), "john,deere,6r", "QRY-001 words")
        eq(#Searchables.getSearchWords(nil), 0, "QRY-001 no text, no words")
        eq(Searchables.toLower("ÄRGER"), "ärger", "QRY-001 lowercase goes through the game's utf8ToLower")
    ''')


@test
def test_store_item_text():
    """What a shop item is searchable by: name, brand, category, mod, and for buildings description and products."""
    env = Env(STORE)
    env.run('''
        local function has(key, search) return Searchables.matchesStoreItem(ITEM[key], Searchables.parseQuery(search)) end
        eq(has("fendt724", "fendt 724"), true, "SHOP-001 brand and name")
        eq(has("fendt724", "large tractors"), true, "SHOP-001 category title")
        eq(has("former", "tedders"), true, "SHOP-001 a category the shop does not know falls back to its name")
        eq(has("trailer", "krone trailers"), true, "SHOP-001 categoryNames list")
        eq(has("trailer", "super pack"), true, "SHOP-003 mod title")
        eq(has("trailer", "jane"), true, "SHOP-003 mod author")
        eq(has("trailer", "mod"), true, "SHOP-003 'mod' finds mod items")
        eq(has("trailer", "tx -mod"), false, "SHOP-003 QRY-003 '-mod' hides mod items")
        eq(has("fendt724", "724 -mod"), true, "SHOP-003 '-mod' keeps base game items")
        eq(has("fendt724", "krone"), false, "SHOP-001 another brand")
        eq(has("silo", "harvest dry"), true, "SHOP-002 building description")
        eq(has("silo", "buildings storage"), true, "SHOP-001 construction category and tab")
        eq(has("bakery", "flour"), true, "SHOP-002 product by name key")
        eq(has("bakery", "bread"), true, "SHOP-002 product by name in a list")
        eq(has("fendt724", "harvest"), false, "SHOP-002 vehicles have no description text")

        -- products come from the building's file, read later: the text is rebuilt until the specs are there
        eq(has("cannery", "peas"), false, "SHOP-004 products unknown before the specs are read")
        StoreItemUtil.loadSpecsFromXML(ITEM.cannery)
        eq(has("cannery", "peas"), true, "SHOP-002 SHOP-004 product by index once the specs are read")
        -- a finished text is kept
        ITEM.fendt724.name = "Renamed"
        eq(has("fendt724", "724"), true, "SHOP-004 finished text is cached")
    ''')


@test
def test_entry_text_and_used_items():
    """List entries: display items, bare store items, entries without a store item; used items and their own price."""
    env = Env(STORE)
    env.run('''
        local function matches(entry, search) return Searchables.matchesEntry(entry, Searchables.parseQuery(search)) end
        eq(Searchables.getEntryStoreItem({storeItem = ITEM.fendt724}), ITEM.fendt724, "SHOP-005 display item")
        eq(Searchables.getEntryStoreItem(ITEM.fendt724), ITEM.fendt724, "SHOP-005 the store item itself")
        eq(Searchables.getEntryStoreItem({title = "Fences"}), nil, "SHOP-005 no store item")
        eq(Searchables.getEntryStoreItem("text"), nil, "SHOP-005 not a table")
        eq(Searchables.getEntryText({title = "Fences", name = "fence01"}), "fence01\\nfences", "SHOP-005 falls back to name and title")
        eq(Searchables.getEntryText(5), "", "SHOP-005 not a table: no text")
        eq(matches({title = "Fences"}, "fence"), true, "SHOP-005 entry without a store item matches by title")
        eq(matches({title = "Fences"}, "fence $<10"), false, "SHOP-005 but never a spec filter")

        local new = {storeItem = ITEM.fendt724}
        local used = {storeItem = ITEM.fendt724, concreteItem = {price = 90000, age = 14, operatingTime = 3600}}
        eq(matches(used, "fendt used"), true, "SHOP-006 'used' finds second hand items")
        eq(matches(new, "fendt used"), false, "SHOP-006 'used' does not find new items")
        eq(matches(used, "$<100k"), true, "SHOP-006 a used item is filtered by its own price")
        eq(matches(new, "$<100k"), false, "SHOP-006 SHOP-010 a new one by the shop price")
        eq(matches(used, "hp>200 $<100k"), true, "SHOP-006 other filters still use the shop's specs")

        local list = {new, used, {title = "Fences"}}
        eq(Searchables.filterEntries(list, Searchables.parseQuery("")), list, "QRY-004 nothing typed: the same list, not a copy")
        eq(#Searchables.filterEntries(list, Searchables.parseQuery("used")), 1, "SHOP-006 filtered list")
    ''')


@test
def test_spec_filters():
    """Numeric filters against shop specs: ranges overlap, strict and inclusive limits, units, items without the spec."""
    env = Env(STORE)
    env.run('''
        local function has(key, search) return Searchables.matchesStoreItem(ITEM[key], Searchables.parseQuery(search)) end
        -- 724 Vario has engines from 150 to 237 hp: it matches when any of them fits
        eq(has("fendt724", "hp>200"), true, "QRY-030 SHOP-011 hp>200 inside the range")
        eq(has("fendt724", "hp>237"), false, "QRY-030 QRY-012 hp>237 is strict")
        eq(has("fendt724", "hp>=237"), true, "QRY-030 hp>=237")
        eq(has("fendt724", "hp<150"), false, "QRY-030 QRY-012 hp<150 is strict")
        eq(has("fendt724", "hp<=150"), true, "QRY-030 hp<=150")
        eq(has("fendt724", "100-149hp"), false, "QRY-030 range below")
        eq(has("fendt724", "230-300hp"), true, "QRY-030 range overlapping the top")
        eq(has("fendt724", "hp=200"), true, "QRY-030 exact value inside the range")
        eq(has("fendt1050", "hp=200"), false, "QRY-030 exact value, other engine")
        eq(has("trailer", "hp>1"), false, "QRY-031 no engine: no hp match")
        eq(has("fendt724", "$<250k"), false, "SHOP-010 QRY-012 price strict")
        eq(has("fendt724", "$250k"), true, "SHOP-010 price exact")
        eq(has("fendt724", "$200k-300k"), true, "SHOP-010 price range")
        eq(has("fendt724", "fendt hp>200 $<300k"), true, "QRY-031 words and two filters")
        eq(has("fendt724", "fendt hp>200 $<200k"), false, "QRY-031 one filter fails")
        -- working width 10 to 12.5 m
        eq(has("former", "width>9"), true, "SHOP-012 width>9")
        eq(has("former", "width<10"), false, "SHOP-012 width<10 strict")
        eq(has("former", "9-11m"), true, "SHOP-012 9-11m")
        eq(has("former", "6-9m"), false, "SHOP-012 6-9m")
        eq(has("fendt724", "width>1"), false, "SHOP-012 QRY-031 a tractor has no working width")
        -- power needed: 60 kW in the file, shown and filtered as hp (81.6)
        eq(has("former", "needhp<100"), true, "SHOP-013 needhp<100")
        eq(has("former", "needhp<80"), false, "SHOP-013 needhp<80")
        -- speed in km/h; tools have a working speed limit; mph is converted
        eq(has("fendt1050", "kph>55"), true, "SHOP-012 kph>55"); eq(has("fendt724", "kph>55"), false, "SHOP-012 kph>55 slower tractor")
        eq(has("former", "kph<30"), true, "SHOP-012 speed limit of a tool")
        eq(has("fendt1050", "mph>35"), true, "QRY-013 35 mph is 56 km/h"); eq(has("fendt724", "mph>35"), false, "QRY-013 50 km/h is under 35 mph")
        -- capacity 30000 to 56000 l, weight
        eq(has("trailer", "l>50000"), true, "SHOP-011 l>50000"); eq(has("trailer", "l<30000"), false, "SHOP-011 l<30000")
        eq(has("fendt724", "t<10"), true, "SHOP-011 t<10"); eq(has("fendt1050", "t<10"), false, "SHOP-011 t<10 heavier")
        -- buildings only have a price
        eq(has("silo", "$<50k"), true, "SHOP-010 building price"); eq(has("silo", "hp>1"), false, "SHOP-010 building hp")

        -- specs are read from the item's file on first use, once
        eq(has("lazy", "hp>50"), true, "SHOP-014 specs read on demand")
        eq(has("lazy", "hp>50"), true, "SHOP-014 again")
        eq(calls("loadSpecs"), 1, "SHOP-014 read once")
        -- an item whose specs can't be read is tried once per kind, then left alone
        eq(has("broken", "hp>50"), false, "SHOP-014 unreadable specs")
        eq(has("broken", "hp>50"), false, "SHOP-014 unreadable specs again")
        eq(calls("loadSpecs"), 2, "SHOP-014 not read again on every search")
        eq(Searchables.getStoreItemValueRange(nil, "power"), nil, "SHOP-005 no store item")
    ''')


@test
def test_model_names_are_not_filters():
    """Model names with a one-letter unit in them (T7, 6M, L 538) are found by name; comparisons still filter."""
    env = Env(STORE)
    env.run('''
        local t7 = {name = "T7.300", species = StoreSpecies.VEHICLE, xmlFilename = "t7.xml", price = 200000, specs = {weight = 9, power = 300}}
        local m6 = {name = "6M 150", species = StoreSpecies.VEHICLE, xmlFilename = "6m.xml", price = 150000, specs = {weight = 7, power = 150}}
        local l538 = {name = "L 538", species = StoreSpecies.VEHICLE, xmlFilename = "l538.xml", price = 180000, specs = {weight = 13}}
        local function has(storeItem, search) return Searchables.matchesStoreItem(storeItem, Searchables.parseQuery(search)) end
        eq(has(t7, "t7"), true, "QRY-014 t7 finds the T7"); eq(has(m6, "t7"), false, "QRY-014 and not the tractor that weighs 7 t")
        eq(has(m6, "6m"), true, "QRY-014 6m finds the 6M"); eq(has(t7, "6m"), false, "QRY-014 and only that")
        eq(has(l538, "l 538"), true, "QRY-014 QRY-015 l 538 finds the L 538"); eq(has(t7, "l 538"), false, "QRY-014 and only that")
        eq(has(t7, "t7 hp>250"), true, "QRY-014 a model name with a filter")
        -- weight still filters with a comparison or a range
        eq(has(t7, "t>8"), true, "QRY-014 t>8"); eq(has(m6, "t>8"), false, "QRY-014 t>8 lighter tractor")
        eq(has(m6, "6-8t"), true, "QRY-014 6-8t"); eq(has(t7, "6-8t"), false, "QRY-014 6-8t heavier tractor")
        eq(has(m6, "t=7"), true, "QRY-014 t=7 is the exact weight"); eq(has(t7, "t=7"), false, "QRY-014 t=7 other weight")
        -- decimal comma in a filter: the Fendt Former works 10 to 12.5 m wide
        eq(has(ITEM.former, "width>12,4"), true, "QRY-021 width>12,4"); eq(has(ITEM.former, "width>12,5"), false, "QRY-021 width>12,5")
    ''')


@test
def test_shop_search_ranking():
    """Whole-shop search: only buyable items, name matches first then by name, with a filter sorted by its value."""
    env = Env(STORE)
    env.run('''
        local function search(text)
            local items = {}
            for i, displayItem in ipairs(SearchablesShop.findDisplayItems(Searchables.parseQuery(text))) do items[i] = displayItem.storeItem end
            return names(items)
        end
        -- hidden, bundle and locked items are not listed; "Fendt Former" has the word in its name, the others in the brand
        eq(search("fendt"), "Fendt Former | 1050 Vario | 724 Vario", "SHOP-020 SHOP-021 name matches first, then by name")
        eq(search("hp>100"), "724 Vario | 1050 Vario | X9 1100", "SHOP-021 sorted by horsepower, lowest first")
        eq(search("$<100k"), "Chainsaw | Broken Plow | Lazy Loader | Fendt Former | TX 560", "SHOP-021 SHOP-020 sorted by price")
        eq(search("fendt $>100k"), "724 Vario | 1050 Vario", "SHOP-021 words and filter")
        eq(search("silo"), "", "SHOP-020 buildings are not in the shop search")
        eq(search("zzz"), "", "SHOP-020 nothing found")
        -- display items are made once per store item
        local made = calls("makeDisplayItem")
        search("fendt")
        eq(calls("makeDisplayItem"), made, "SHOP-022 display items are reused")
    ''')


@test
def test_is_instance_of():
    """Class checks used to recognize shop pages."""
    env = Env()
    env.run('''
        local frame = ShopItemsFrame.new()
        eq(Searchables.isInstanceOf(frame, ShopItemsFrame), true, "SHOP-031 isa")
        eq(Searchables.isInstanceOf(frame, ShopCategoriesFrame), false, "SHOP-031 another class")
        eq(Searchables.isInstanceOf(frame, nil), false, "SHOP-031 class missing in this game version")
        eq(Searchables.isInstanceOf("text", ShopItemsFrame), false, "SHOP-031 not an object")
        eq(Searchables.isInstanceOf({}, ShopItemsFrame), false, "SHOP-031 plain table")
        -- objects without isa(): walk class() / superClass()
        local base, sub = {}, {}
        base.superClass = function() return nil end
        sub.superClass = function() return base end
        local object = {class = function() return sub end}
        eq(Searchables.isInstanceOf(object, base), true, "SHOP-031 superclass through class()")
        eq(Searchables.isInstanceOf(object, ShopItemsFrame), false, "SHOP-031 unrelated class through class()")
    ''')


@test
def test_recent_searches():
    """Recent searches: newest first, no duplicates, at most five, saved to modSettings and read back."""
    env = Env()
    env.run('''
        for _, text in ipairs({"fendt", "hp>200", "  wool ", "FENDT", "", "a", "b", "c"}) do Searchables.addRecentSearch("shop", text) end
        Searchables.addRecentSearch("map", "field 12")
        Searchables.addRecentSearch(nil, "ignored")
        eq(table.concat(Searchables.getRecentSearches("shop"), "|"), "c|b|a|FENDT|wool", "BOX-030 newest first, one fendt, five kept")
        Searchables.recentSearches = {}
        Searchables.loadRecentSearches()
        eq(table.concat(Searchables.getRecentSearches("shop"), "|"), "c|b|a|FENDT|wool", "BOX-032 read back from the file")
        eq(table.concat(Searchables.getRecentSearches("map"), "|"), "field 12", "BOX-030 per box")
        eq(#Searchables.getRecentSearches("construction"), 0, "BOX-030 a box without searches")
        -- typed again in another case: moved to the top, not kept twice
        Searchables.addRecentSearch("construction", "Silo"); Searchables.addRecentSearch("construction", "bakery")
        Searchables.addRecentSearch("construction", "silo")
        eq(table.concat(Searchables.getRecentSearches("construction"), "|"), "silo|bakery", "BOX-030 compared in any case")
    ''')
    assert os.path.exists(env.profile + "modSettings/FS25_Searchables.xml"), "BOX-032 the recent searches file was not written"


# ================================================================================================ 2. map search
@test
def test_map_scan_stock():
    """Pallets, big bags and bales: what is scanned, how it is grouped and valued, what lies on fields."""
    env = Env(STORE, WORLD)
    env.run('''
        local items = WheresMyStuff.scanItems(1)
        table.sort(items, function(a, b) return a.x > b.x end)
        local seen = {}
        for i, item in ipairs(items) do seen[i] = string.format("%s:%d:%d", item.kind, item.fillTypeIndex, item.fillLevel) end
        -- not: the neighbor's pallet, vehicles, the bale hidden inside a storage, things that are not bales
        eq(table.concat(seen, " "), string.format("pallet:%d:0 bigBag:%d:1000 pallet:%d:1500 pallet:%d:500 bale:%d:4000",
            FillType.UNKNOWN, FillType.LIME, FillType.WOOL, FillType.WOOL, FillType.STRAW), "FIND-020 our stock")
        eq(#WheresMyStuff.scanItems(nil), 6, "every farm")
        eq(#WheresMyStuff.scanItems(2), 1, "FIND-020 the neighbor")

        local groups = WheresMyStuff.groupItems(WheresMyStuff.scanItems(1))
        eq(names(groups, "title"), "Wool | Straw | Lime | Empty pallets / big bags", "CMD-012 groups, most valuable first")
        eq(groups[1].pallet, 2, "CMD-012 wool pallets"); eq(groups[1].liters, 2000, "CMD-012 wool liters"); eq(groups[1].value, 2000, "CMD-012 wool value")
        eq(groups[2].bale, 1, "CMD-012 straw bales"); eq(groups[3].bigBag, 1, "CMD-012 lime big bags")
        eq(WheresMyStuff.formatCounts(groups[1]), "2 pallets", "CMD-012 counts")
        eq(WheresMyStuff.findGroup(groups, "wool"), groups[1], "CMD-013 group by name, any case")
        eq(WheresMyStuff.findGroup(groups, "empty"), groups[4], "CMD-013 the empty group")
        eq(WheresMyStuff.findGroup(groups, "milk"), nil, "CMD-013 no such group")

        -- the bale lies on the farmland of field 5
        local leftovers = WheresMyStuff.getLeftovers(WheresMyStuff.scanItems(1))
        eq(#leftovers, 1, "CMD-014 items on fields"); eq(leftovers[1].kind, "bale", "CMD-014 the bale")
        local location, onField = WheresMyStuff.getLocation(-100, 10)
        eq(location, "Field 5", "CMD-021 location name"); eq(onField, true, "CMD-014 CMD-021 on a field")
        eq(WheresMyStuff.getLocation(-900, 0), "Farmland 44", "CMD-021 farmland without a field")
        eq(WheresMyStuff.getLocation(3000, 3000), "Off farmland", "CMD-021 off the map's farmlands")

        eq(WheresMyStuff.formatNumber(1234567), "1,234,567", "CMD-021 thousands"); eq(WheresMyStuff.formatNumber(999.6), "1,000", "CMD-021 rounded")
        eq(WheresMyStuff.formatNumber(-1500), "-1,500", "CMD-021 negative"); eq(WheresMyStuff.formatNumber(0), "0", "CMD-021 zero")
    ''')


@test
def test_map_search_vehicles_and_stock():
    """Map search for vehicles (name, type, plate, condition, shop specs) and stock (fill type, kind, fill level)."""
    env = Env(STORE, WORLD)
    env.run('''
        -- our tractor only: not the neighbor's, not the shop preview. Low fuel and damage are shown on it.
        eq(found("fendt"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-010 FIND-013 by name")
        eq(found("large tractors"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-010 by shop category")
        eq(found("ab123"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-010 by license plate without the dash")
        eq(found("ab-123"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-010 by license plate as written")
        eq(found("vehicle"), "Fendt 724 Vario (fuel 10%, damage 50%) | John Deere X9 (helper working, leased)", "FIND-003 FIND-012 MARK-001 every vehicle, nearest first")
        eq(found("fuel<20"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-014 FIND-005 fuel filter")
        eq(found("fuel>50"), "John Deere X9 (helper working, leased)", "FIND-014 fuel filter the other way")
        eq(found("fuel"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-011 QRY-018 'fuel' alone: low on fuel")
        eq(found("damaged"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-011 damaged")
        eq(found("damage>60"), "", "FIND-014 damage filter")
        eq(found("parked"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-012 parked")
        eq(found("helper"), "John Deere X9 (helper working, leased)", "FIND-012 helper")
        eq(found("leased"), "John Deere X9 (helper working, leased)", "FIND-012 leased")
        eq(found("vehicle hp>300"), "John Deere X9 (helper working, leased)", "FIND-005 shop specs of owned vehicles")
        eq(found("vehicle -deere"), "Fendt 724 Vario (fuel 10%, damage 50%)", "QRY-003 FIND-001 excluded word")

        eq(found("wool"), "Wool (Pallet) - 500 L | Wool (Pallet) - 1,500 L", "FIND-021 MARK-001 pallets by fill type, nearest first")
        eq(found("wool l>1000"), "Wool (Pallet) - 1,500 L", "FIND-005 fill level filter")
        eq(found("big bag"), "Lime (Big bag) - 1,000 L", "FIND-021 big bags")
        eq(found("round bale"), "Straw (Bale) - 4,000 L", "FIND-021 round bales")
        eq(found("square bale"), "", "FIND-021 no square bales")
        eq(found("empty"), "Empty (Pallet)", "FIND-021 empty pallets")
        eq(found("pallet"), "Wool (Pallet) - 500 L | Wool (Pallet) - 1,500 L | Empty (Pallet)", "FIND-003 by kind")
        eq(found("neighbor"), "", "FIND-010 FIND-020 nothing of another farm")
        eq(#WheresMyStuff.search("", 1), 0, "FIND-001 nothing typed")
        eq(#WheresMyStuff.search("-wool", 1), 0, "FIND-001 only an excluded word")
    ''')


@test
def test_map_search_buildings_storage_selling():
    """Buildings with animal and production status, stored goods, and where to sell."""
    env = Env(STORE, WORLD)
    env.run('''
        eq(found("silo"), "Grain Silo", "FIND-030 by name, type and category")
        eq(found("water"), "Cow Barn (12 animals; low: Water, Cleanliness)", "FIND-031 pens say what is low (also bars where full is bad)")
        eq(found("needs care"), "Cow Barn (12 animals; low: Water, Cleanliness)", "FIND-031 pens needing care")
        eq(found("missing"), "Bakery (makes Bread; missing Flour; full Bread)", "FIND-032 production missing an input")
        eq(found("flour"), "Bakery (makes Bread; missing Flour; full Bread)", "FIND-032 production by what it needs")
        eq(found("makes bread"), "Bakery (makes Bread; missing Flour; full Bread)", "FIND-032 production by what it makes")
        eq(found("elevator"), "Grain Elevator", "FIND-030 public buildings are found too")
        eq(found("shed"), "", "FIND-030 not the neighbor's buildings")
        eq(found("building"), "Grain Silo | Cow Barn (12 animals; low: Water, Cleanliness) | Bakery (makes Bread; missing Flour; full Bread)"
            .. " | Grain Elevator | Ready Mix Plant", "FIND-030 FIND-003 every building, nearest first")

        -- "stored <goods>": our storages only, with how much; under half a liter does not count
        eq(found("stored wheat"), "Grain Silo: Wheat 25,000 l", "FIND-040 stored wheat")
        eq(found("stored wheat l>30000"), "", "FIND-040 stored with a fill level filter")
        eq(found("stored wheat l>20000"), "Grain Silo: Wheat 25,000 l", "FIND-040 stored with a fill level filter that fits")
        eq(found("stored"), "Grain Silo: Wheat 25,000 l", "FIND-040 everything stored")
        eq(found("stored wool"), "", "FIND-040 0.2 l of wool is nothing")

        -- "sell <goods>": selling points on the price list, price per 1000 l, best one marked
        eq(found("sell wheat"), "Grain Elevator: Wheat $250 / 1000 l | Mill: Wheat $500 / 1000 l (best price)", "FIND-050 FIND-051 sell wheat")
        eq(found("sell wool"), "Grain Elevator: Wool $1500 / 1000 l (best price)", "FIND-050 FIND-051 sell wool")
        eq(found("sell peas"), "", "FIND-050 nobody buys peas")
        eq(WheresMyStuff.hotspots[1] == nil, true, "MARK-001 no markers when nothing is found")
    ''')


@test
def test_map_search_fields_and_land():
    """Fields with crop and work to do, properties by number, land for sale, NPC owners, contracts."""
    env = Env(STORE, WORLD)
    env.run('''
        eq(found("wheat"), "Field 5 (Wheat, ready to harvest, needs lime) | Field 12 (Wheat, growing, needs fertilizer)", "FIND-061 fields by crop")
        -- a field state word searches fields only (the Ready Mix Plant is a building)
        eq(found("ready"), "Field 5 (Wheat, ready to harvest, needs lime)", "FIND-061 FIND-063 ready to harvest")
        eq(found("wheat growing"), "Field 12 (Wheat, growing, needs fertilizer)", "FIND-061 FIND-063 growing")
        eq(found("mix"), "Ready Mix Plant", "FIND-063 the plant is found otherwise")
        eq(found("fertilize"), "Field 12 (Wheat, growing, needs fertilizer)", "FIND-061 needs fertilizer")
        -- "lime" finds the field that needs it and the lime itself
        eq(found("lime"), "Lime (Big bag) - 1,000 L | Field 5 (Wheat, ready to harvest, needs lime)", "FIND-061 lime")
        eq(found("owned"), "Field 5 (Wheat, ready to harvest, needs lime)", "FIND-060 FIND-006 our own land: the field, not also its property")

        -- numbers match whole numbers; a property is left out when its field matched
        eq(found("178"), "Field 178", "FIND-004 FIND-006 field 178, not property 1780, not also property 178")
        eq(found("1780"), "Property 1780", "FIND-004 FIND-070 property 1780")
        eq(found("17"), "", "FIND-004 part of a number")
        eq(found("44"), "Property 44 (for sale, $250000, 2.2 ha)", "FIND-006 FIND-070 a property without a field")
        eq(found("property"), "Property 5 | Property 12 (for sale, $80000, 6.4 ha) | Property 178 (for sale, $120000, 4.2 ha)"
            .. " | Property 44 (for sale, $250000, 2.2 ha) | Property 1780", "FIND-070 FIND-003 every property on the farmlands screen, nearest first")

        eq(found("for sale $<100k ha>5"), "Property 12 (for sale, $80000, 6.4 ha)", "FIND-070 FIND-005 land for sale by price and size")
        eq(found("for sale"), "Property 12 (for sale, $80000, 6.4 ha) | Property 178 (for sale, $120000, 4.2 ha)"
            .. " | Property 44 (for sale, $250000, 2.2 ha)", "FIND-070 FIND-052 'for sale' is not a selling search")
        eq(found("huber"), "Field 12 (Wheat, growing, needs fertilizer)", "FIND-060 land of an NPC farmer (npcIndex)")
        eq(found("miller"), "Field 178", "FIND-060 land of an NPC farmer (getNPC)")
        eq(found("field ha>5"), "Field 12 (Wheat, growing, needs fertilizer)", "FIND-005 field size")

        -- contracts only when asked for: open ones and the ones our farm works on
        eq(found("contract"), "Harvesting: Field 12 ($5000, available) | Fertilizing: Field 178 ($3000, active)", "FIND-080 contracts")
        eq(found("contract huber"), "Harvesting: Field 12 ($5000, available)", "FIND-080 contracts of a farmer")
        eq(found("contract $>4000"), "Harvesting: Field 12 ($5000, available)", "FIND-080 FIND-005 contracts by reward")
        eq(found("harvesting"), "", "FIND-080 FIND-002 contracts are not in a plain search")

        -- the ground is read again after a few seconds, not on every letter
        FIELD_STATES["-100:0"].growthState = 8
        eq(found("withered"), "", "FIND-064 field status is kept for a moment")
        g_time = g_time + WheresMyStuff.FIELD_STATUS_MAX_AGE + 1
        eq(found("withered"), "Field 5 (Wheat, withered, needs lime)", "FIND-064 FIND-061 and read again later")
        -- work the game's settings switch off does not count
        g_currentMission.missionInfo.limeRequired = false
        g_time = g_time + WheresMyStuff.FIELD_STATUS_MAX_AGE + 1
        eq(found("5"), "Field 5 (Wheat, withered)", "FIND-062 lime switched off")
    ''')


@test
def test_map_number_search_uses_own_names():
    """A typed number matches a thing's own number or name, not the numbers the mod adds to its label."""
    env = Env(STORE, WORLD)
    env.run('''
        -- the thing's own numbers
        eq(found("12"), "Field 12 (Wheat, growing, needs fertilizer)", "FIND-004 field 12, not the barn with 12 animals")
        eq(found("5"), "Field 5 (Wheat, ready to harvest, needs lime)", "FIND-004 field 5")
        eq(found("724"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-004 a model number in the name")
        eq(found("123"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-004 the number of a license plate")
        eq(found("contract 12"), "Harvesting: Field 12 ($5000, available)", "FIND-004 FIND-080 the contract on field 12")
        -- numbers of the label: fuel and damage percent, liters, animals, price, hectares, reward
        eq(found("10"), "", "FIND-004 10% fuel is not field 10"); eq(found("50"), "", "FIND-004 50% damage")
        eq(found("500"), "", "FIND-004 a 500 l pallet"); eq(found("1"), "", "FIND-004 the 1 of 1,500 l and 1,000 l")
        eq(found("80000"), "", "FIND-004 a price"); eq(found("4"), "", "FIND-004 the 4 of 6.4 ha"); eq(found("6"), "", "FIND-004 the 6 of 6.4 ha")
        eq(found("contract 5000"), "", "FIND-004 a reward")
        -- the label itself is still shown and still searchable by words and filters
        eq(found("wool l>1000"), "Wool (Pallet) - 1,500 L", "FIND-005 liters are a filter")
        eq(found("for sale $<100k"), "Property 12 (for sale, $80000, 6.4 ha)", "FIND-005 price is a filter")
        -- a result made without an own name is matched by its name
        local result = WheresMyStuff.newResult("field", "Field 9", "Field", nil, 0, 0, "")
        eq(WheresMyStuff.matchesSearch(result, {"9"}), true, "FIND-004 no own name: the name counts")
    ''')


@test
def test_map_hotspots():
    """Markers: one per result, nearest first, capped; they follow their object and hide when it is gone."""
    env = Env(STORE, WORLD)
    env.run('''
        local matches = WheresMyStuff.runSearch("wool", 1)
        eq(#WheresMyStuff.hotspots, 2, "MARK-001 one marker per match"); eq(#MAP_HOTSPOTS, 2, "MARK-001 added to the map")
        eq(WheresMyStuff.searchQuery, "wool", "MARK-005 the search is remembered"); eq(WheresMyStuff.searchMatchCount, 2, "MARK-005 match count")
        local hotspot = WheresMyStuff.hotspots[1]
        eq(hotspot:getName(), "Wool (Pallet) - 500 L", "MARK-001 MARK-003 nearest first")
        eq(hotspot.kind, "pallet", "MARK-010 kind"); eq(hotspot:getCategory(), MapHotspot.CATEGORY_OTHER, "MARK-003 map filter")
        eq(table.concat(WheresMyStuffHotspot.getColor("pallet"), ","), "1,0.6,0.1,1", "MARK-010 pallet color")
        eq(table.concat(WheresMyStuffHotspot.getColor("something new"), ","), "1,1,1,1", "MARK-010 unknown kind: white")
        for kind in pairs(WheresMyStuff.KIND_SEARCH_WORDS) do
            eq(WheresMyStuffHotspot.COLORS[kind] ~= nil, true, "a color for kind " .. kind)
        end

        -- follows the pallet, hides when it is sold
        local x, z = hotspot:getWorldPosition()
        eq(x, 10, "MARK-004 position"); eq(z, 0, "MARK-004 position z")
        NODES[VEHICLE.woolSmall.rootNode] = {77, 0, 88}
        x, z = hotspot:getWorldPosition()
        eq(x, 77, "MARK-004 follows its object"); eq(z, 88, "MARK-004 follows its object z")
        NODES[VEHICLE.woolSmall.rootNode] = nil
        eq(hotspot:getIsVisible(), false, "MARK-004 hidden once the object is gone")
        x, z = hotspot:getWorldPosition()
        eq(x, 10, "MARK-004 last known position")
        NODES[VEHICLE.woolSmall.rootNode] = {10, 0, 0}

        -- fields have no object: fixed position, always there
        WheresMyStuff.runSearch("178", 1)
        eq(#MAP_HOTSPOTS, 1, "MARK-001 the old markers are removed")
        local fieldHotspot = WheresMyStuff.hotspots[1]
        eq(fieldHotspot:getIsStatic(), true, "MARK-004 a field marker is static"); eq(fieldHotspot:getIsVisible(), true, "MARK-004 and visible")
        x, z = fieldHotspot:getWorldPosition()
        eq(x, -500, "MARK-004 field position"); eq(z, 500, "MARK-004 field position z")

        -- at most MAX_HOTSPOTS, the nearest ones; objects without a scene node (0) get none
        WheresMyStuff.MAX_HOTSPOTS = 3
        local items = {}
        for i = 1, 5 do items[i] = {kind = "field", name = "far " .. (6 - i), x = (6 - i) * 100, z = 0} end
        local hotspots, skipped = WheresMyStuff.showHotspots(items)
        eq(names(hotspots), "far 1 | far 2 | far 3", "MARK-001 the nearest are marked"); eq(skipped, 2, "MARK-001 left out")
        hotspots = WheresMyStuff.showHotspots({{kind = "building", name = "no node", node = 0, x = 1, z = 1}})
        eq(#hotspots, 0, "MARK-001 no marker without a scene node")

        WheresMyStuff.runSearch("wool", 1)
        WheresMyStuff.removeHotspots()
        eq(#MAP_HOTSPOTS, 0, "MARK-002 all removed"); eq(WheresMyStuff.searchQuery, nil, "MARK-002 search forgotten")
    ''')


@test
def test_map_console_commands():
    """The wms console commands on the fake farm."""
    env = Env(STORE, WORLD)
    env.run('''
        print = function() end   -- the commands print their lists
        eq(WheresMyStuff:consoleSummary(), "Total estimated value: $2,600. Use 'wmsList <fillType>' to see where items are.", "CMD-012 wmsSummary")
        eq(WheresMyStuff:consoleSummary("x"), "Invalid farm id 'x'", "CMD-011 wmsSummary with a bad farm")
        eq(WheresMyStuff:consoleSummary("7"), "Farm 7 has no pallets, big bags or bales.", "CMD-012 wmsSummary of an empty farm")
        eq(WheresMyStuff:consoleList("wool"), "2 item(s). Use 'wmsShow WOOL' to mark them on the map.", "CMD-013 wmsList")
        eq(WheresMyStuff:consoleLeftovers(), "1 item(s) on fields. Use 'wmsShow LEFTOVERS' to mark them on the map.", "CMD-014 wmsLeftovers")
        eq(WheresMyStuff:consoleGoto("wool"), "Target set: Wool (Pallet) - 500 L at Off farmland.", "CMD-017 wmsGoto")
        eq(MAP_TARGET, WheresMyStuff.hotspots[1], "CMD-017 the nearest is the map target")
        eq(WheresMyStuff:consoleTarget("2"), "Target set: Wool (Pallet) - 1,500 L at Off farmland.", "CMD-018 wmsTarget")
        eq(WheresMyStuff:consoleTarget("9"), "Pick a number from 1 to 2.", "CMD-018 wmsTarget out of range")
        eq(WheresMyStuff:consoleHide(), "Removed 2 map marker(s).", "CMD-016 wmsHide")
        eq(WheresMyStuff:consoleFind("john", "deere"), "1 match(es) for 'john deere', marked on the map. Use 'wmsTarget <number>' to navigate to one.", "CMD-019 wmsFind")
        eq(WheresMyStuff:consoleFind("zzz"), "Nothing matching 'zzz'.", "CMD-019 wmsFind without a match")
        eq(WheresMyStuff:consoleFind("ZZZ", "", "Yyy"), "Nothing matching 'zzz yyy'.", "CMD-019 the answer quotes the words, lowercase")
        eq(WheresMyStuff:consoleField("5"), "  search sees: Wheat, ready to harvest, needs lime", "CMD-020 wmsField")
        eq(WheresMyStuff:consoleField("77"), "No field 77. Usage: wmsField <field number>", "CMD-020 wmsField unknown")
        -- a spectator has no farm
        g_currentMission.getFarmId = function() return FarmManager.SPECTATOR_FARM_ID end
        eq(WheresMyStuff:consoleSummary(), "No farm selected. Join a farm or pass a farm id.", "CMD-011 no farm")
    ''')


@test
def test_map_search_without_game_systems():
    """The map search copes when parts of the game are missing (other game version, dedicated server)."""
    env = Env(STORE, WORLD)
    env.run('''
        local mission = g_currentMission
        mission.vehicleSystem, mission.itemSystem, mission.placeableSystem, mission.storageSystem, mission.economyManager = nil, nil, nil, nil, nil
        g_missionManager, g_cameraManager, g_npcManager, FieldState = nil, nil, nil, nil
        eq(found("fendt"), "", "FIND-007 no vehicle system"); eq(found("wool"), "", "FIND-007 no stock"); eq(found("silo"), "", "FIND-007 no placeables")
        eq(found("sell wheat"), "", "FIND-007 no storage system: nothing to sell to"); eq(found("stored wheat"), "", "FIND-007 no storages")
        eq(found("contract"), "", "FIND-007 no mission manager")
        -- fields are still found, without crop status
        eq(found("field 5"), "Field 5", "FIND-007 fields without FieldState")
        eq(#WheresMyStuff.runSearch("property", 1), 5, "FIND-007 MARK-001 properties, unsorted without a camera")
        eq(WheresMyStuff.getViewerPosition(), nil, "FIND-007 no camera")
        -- vehicles the mod can't ask about fuel, damage or plates
        mission.vehicleSystem = {vehicles = {{rootNode = VEHICLE.tractor.rootNode, typeName = "locomotive", getOwnerFarmId = function() return 1 end}}}
        eq(found("locomotive"), "locomotive", "FIND-010 FIND-007 a bare vehicle is named by its type")
    ''')


# ================================================================================================ 3. GUI
@test
def test_search_box_layout_files():
    """gui/searchBox.xml has the elements the script looks up, and its own profiles exist in searchablesProfiles.xml."""
    box = ET.parse(os.path.join(ROOT, "gui", "searchBox.xml")).getroot()
    ids = {e.get("id") for e in box.iter() if e.get("id")}
    looked_up = set(re.findall(r'getDescendantById\("(\w+)"\)', read("scripts/SearchablesSearchBox.lua")))
    assert looked_up, "BOX-003 no getDescendantById calls found in SearchablesSearchBox.lua"
    check(sorted(looked_up - ids), [], "BOX-003 ids the script looks up but searchBox.xml does not have")
    profiles = {e.get("name") for e in ET.parse(os.path.join(ROOT, "gui", "searchablesProfiles.xml")).getroot().iter("Profile")}
    used = {e.get("profile") for e in box.iter() if (e.get("profile") or "").startswith("searchables")}
    check(sorted(used - profiles), [], "BOX-003 searchables* profiles used in searchBox.xml but not defined")
    # the shop looks for the Balance panel by these game profiles; the input's icon box sticks out by ICON_BOX_WIDTH
    assert box.find(".//TextInput") is not None, "BOX-003 searchBox.xml has no TextInput"


@test
def test_translations_cover_script_texts():
    """Every text the scripts ask for is in translation_en.xml (also the keys built from kinds and states)."""
    env = Env()
    keys = set()
    for script in SCRIPTS:
        keys |= set(re.findall(r'getText\("(searchables_\w+)"\)', read(script)))
    keys |= {"searchables_kind_" + kind for kind in env.lua.eval("WheresMyStuff.KIND_SEARCH_WORDS")}
    keys |= {"searchables_state_" + state for state in env.lua.eval("WheresMyStuff.FIELD_STATUS_WORDS")}
    assert len(keys) > 40, "too few text keys found in the scripts: %d" % len(keys)
    check(sorted(k for k in keys if k not in TEXTS), [], "MOD-004 texts missing in translation_en.xml")
    check(sorted(a for a in ACTIONS if "input_" + a not in TEXTS), [], "MOD-004 actions without an input_ text")
    # format texts must keep their placeholders
    for key, count in (("searchables_countFound", 1), ("searchables_countOf", 2), ("searchables_fieldName", 1),
                       ("searchables_farmlandName", 1), ("searchables_animalCount", 1), ("searchables_moreResults", 1)):
        check(len(re.findall(r"%[ds]", TEXTS[key])), count, "MOD-005 placeholders in " + key)


@test
def test_search_box_element():
    """The box itself: made from gui/searchBox.xml as the view's last child, count text, clear, X click, failures."""
    env = Env()
    broken = os.path.join(TMP, "boxWithoutInput.xml")
    open(broken, "w", encoding="utf-8").write('<GUI><GuiElement profile="searchablesBox"><Text id="searchablesCount"/></GuiElement></GUI>')
    env.lua.globals().BROKEN_BOX_FILENAME = broken
    env.run('''
        local changes = {}
        local first = El.new({id = "gameElement"})
        local view = El.new({elements = {first}})
        local screen = ShopMenu.new({name = "screen"})
        g_gui.screens[ShopMenu] = view
        local box = SearchablesSearchBox.new(screen, "Type here", function(text) table.insert(changes, text) end)
        eq(view.elements[1], first, "BOX-001 the game's elements stay first")
        eq(view.elements[2], box.root, "BOX-001 the box is the last child: drawn on top")
        eq(box.input.typeName, "TextInput", "BOX-001 the input is the TextInput of searchBox.xml")
        eq(box.input.target, screen, "BOX-001 the screen is the input's target")
        eq(box.placeholder:getText(), "Type here", "BOX-010 placeholder text")
        eq(box.iconBox ~= nil and box.penIcon ~= nil and box.clearIcon ~= nil and box.countText ~= nil, true, "BOX-003 icons and count text found")

        box:setCount(3, 10); eq(box.countText:getText(), "3 of 10", "BOX-013 count of total")
        box:setCount(10, 10); eq(box.countText:getText(), "10 found", "BOX-013 everything shown")
        box:setCount(4); eq(box.countText:getText(), "4 found", "BOX-013 no total")
        box:setCount(0, 10); eq(box.countText:getText(), "nothing found", "BOX-013 nothing")
        box:setCount(nil); eq(box.countText:getText(), "", "BOX-013 cleared")

        -- a box that already has text on its first update (the map box showing the last search): only the X, not the pen too
        local restored = SearchablesSearchBox.new(screen, nil, nil)
        restored.input:setText("wool"); restored.lastText = "wool"
        restored:update()
        eq(restored.clearIcon.visible, true, "BOX-012 X shown with text on the first update"); eq(restored.penIcon.visible, false, "BOX-012 and no pen under it")
        restored:delete()

        -- typed or pasted text is noticed on update, once
        box:update()
        eq(box.clearIcon.visible, false, "BOX-012 no X in an empty box"); eq(box.penIcon.visible, true, "BOX-012 but the pen")
        box.input:setText("fendt"); box:update(); box:update()
        eq(table.concat(changes, "|"), "fendt", "BOX-011 onChanged once per change")
        eq(box.clearIcon.visible, true, "BOX-012 X shown with text"); eq(box.penIcon.visible, false, "BOX-012 pen hidden with text")
        eq(box:hasText(), true, "hasText")
        -- Esc clears and tells the owner; reset() clears quietly
        box.input.onEscPressedCallback()
        eq(table.concat(changes, "|"), "fendt|", "BOX-014 Esc clears"); eq(box:getText(), "", "BOX-014 text gone")
        box:update()
        eq(box.clearIcon.visible, false, "BOX-012 X hidden when empty"); eq(box.placeholder.visible, true, "BOX-010 placeholder back")
        box.input:setText("abc"); box:update(); box:reset(); box:update()
        eq(table.concat(changes, "|"), "fendt||abc", "BOX-016 reset does not call onChanged")

        -- the X at the right: a click clears, the game's own mouse handling is skipped; other clicks go to the game
        box:setPosition(0.5, 0.5)
        box.input:setText("wool"); box:update()
        local x, y = box.iconBox.absPosition[1] + 0.001, box.iconBox.absPosition[2] + 0.001
        eq(x > 0.5, true, "BOX-014 the icon box moved with the box")
        Gui.mouseEvent(g_gui, x, y, true, false, Input.MOUSE_BUTTON_LEFT)
        eq(box:getText(), "wool", "BOX-014 mouse down does not clear yet")
        Gui.mouseEvent(g_gui, x, y, false, true, Input.MOUSE_BUTTON_LEFT)
        eq(box:getText(), "", "BOX-014 mouse up on the X clears"); eq(calls("Gui.mouseEvent"), 0, "BOX-014 the click did not reach the game")
        Gui.mouseEvent(g_gui, 0.1, 0.1, false, true, Input.MOUSE_BUTTON_LEFT)
        eq(calls("Gui.mouseEvent"), 1, "BOX-014 a click elsewhere goes to the game")

        -- focus (Ctrl+F): cursor in the box, on-screen keyboard; not while hidden
        eq(box:focus(), true, "BOX-020 focus"); eq(box:getIsCapturing(), true, "BOX-020 typing"); eq(box.input.imeOpened, true, "BOX-020 on-screen keyboard")
        box:setVisible(false)
        eq(box:getIsCapturing(), false, "BOX-021 hiding stops typing"); eq(box:focus(), false, "BOX-020 no focus while hidden")

        box:delete()
        eq(#view.elements, 1, "BOX-005 delete removes the box from the view")
        box:delete()   -- twice, and after the game deleted the screen: no error

        -- no view, no layout file, a layout without the input: an error in the log, no box, no Lua error
        g_gui.screens[ShopMenu] = nil
        eq(SearchablesSearchBox.new(ShopMenu.new({name = "bare", elements = {}}), nil, nil), nil, "BOX-002 screen without a view")
        eq(logged("has no view"), true, "BOX-002 logged")
        g_gui.screens[ShopMenu] = view
        local filename = Searchables.SEARCH_BOX_FILENAME
        Searchables.SEARCH_BOX_FILENAME = filename .. ".missing"
        eq(SearchablesSearchBox.new(screen, nil, nil), nil, "BOX-002 layout file missing")
        eq(logged("Could not load"), true, "BOX-002 logged")
        Searchables.SEARCH_BOX_FILENAME = BROKEN_BOX_FILENAME   -- a layout where the text input has another id
        eq(SearchablesSearchBox.new(screen, nil, nil), nil, "BOX-002 layout without the input")
        eq(logged("could not be created"), true, "BOX-002 logged")
        eq(#view.elements, 1, "BOX-002 nothing left behind in the view")
    ''')


@test
def test_search_box_recent_list():
    """Recent searches under an empty box that is being typed in: drawn after the screen, a click picks one."""
    env = Env()
    env.run('''
        local changes = {}
        local screen = ShopMenu.new({name = "screen", elements = {El.new()}})   -- no g_gui.screens entry: first element is the view
        local box = SearchablesSearchBox.new(screen, nil, function(text) table.insert(changes, text) end)
        eq(screen.elements[1].elements[1], box.root, "BOX-001 falls back to the screen's first element")
        box:setPosition(0.4, 0.8)
        box.recentKey = "shop"
        Searchables.recentSearches.shop = {"fendt", "hp>200"}

        Gui.draw(g_gui)
        eq(#box.recentRows, 0, "BOX-033 not shown while not typing")
        box:captureInput()
        Gui.draw(g_gui)
        eq(#box.recentRows, 2, "BOX-033 shown while typing in an empty box")
        eq(table.concat(DRAWN, "|"), "Recent searches|fendt|hp>200", "BOX-033 drawn texts")
        eq(calls("Gui.draw"), 2, "BOX-033 the game's own draw still runs")

        local row = box.recentRows[2]
        Gui.mouseEvent(g_gui, row.x + 0.01, row.y + row.height * 0.5, false, true, Input.MOUSE_BUTTON_LEFT)
        eq(box:getText(), "hp>200", "BOX-034 a click types the search"); eq(table.concat(changes, "|"), "hp>200", "BOX-034 and runs it")
        eq(box:getIsCapturing(), true, "BOX-034 the box keeps the cursor")
        eq(calls("Gui.mouseEvent"), 0, "BOX-034 the click did not reach the game")
        Gui.draw(g_gui)
        eq(#box.recentRows, 0, "BOX-033 hidden once there is text")

        -- typing ends: the search is remembered
        box:update(); box:releaseInput(); box:update()
        eq(Searchables.getRecentSearches("shop")[1], "hp>200", "BOX-031 remembered, newest first")
        eq(#Searchables.getRecentSearches("shop"), 2, "BOX-030 no duplicate")
    ''')


@test
def test_shop_box_position():
    """The shop box goes under the Balance panel found in the view; without it to the button bar, else a corner."""
    env = Env(STORE, SCREENS)
    env.run('''
        local menu, frame, view, balance = makeShop()
        local box = SearchablesShop.box
        eq(calls("ShopMenu.update"), 1, "SHOP-030 the game's update still runs")
        eq(view.elements[#view.elements], box.root, "SHOP-030 BOX-001 the box was added to the shop's view")
        eq(box.recentKey, "shop", "SHOP-030 recent searches key"); eq(box.root.visible, true, "SHOP-031 visible on the tile page")
        local width, height = box:getSize()
        near(width, 0.15 + 31 / 1920, "BOX-004 box width includes the icon box")
        near(box.root.absPosition[1], 0.8, "SHOP-032 left edge of the Balance panel")
        near(box.root.absPosition[2], 0.9 - 12 / 1080 - height, "SHOP-032 just under the Balance panel")

        -- nudged with searchablesMove
        eq(Searchables:consoleMove("shop", "10", "-5"), "Offset is now 10, -5 px. Put these values in OFFSET_X / OFFSET_Y to keep them.", "CMD-002 searchablesMove")
        near(box.root.absPosition[1], 0.8 + 10 / 1920, "CMD-002 moved right"); near(box.root.absPosition[2], 0.9 - 12 / 1080 - height - 5 / 1080, "CMD-002 moved down")
        eq(Searchables:consoleMove("nowhere", "1", "1"):sub(1, 6), "Usage:", "CMD-002 searchablesMove usage")
        SearchablesShop.OFFSET_X, SearchablesShop.OFFSET_Y = 0, 0

        -- the wider Balance panel (with slots) has another profile
        balance.profile = "fs25_shopMoneySlotsBoxBg"
        SearchablesShop.balancePanel = nil
        g_time = g_time + 1000
        ShopMenu.update(menu, 16)
        near(box.root.absPosition[1], 0.8, "SHOP-032 the slots variant is found too")

        -- Balance panel hidden (or renamed by a game patch): right end of the bottom button bar
        balance:setVisible(false)
        g_time = g_time + 1000
        ShopMenu.update(menu, 16)
        near(box.root.absPosition[1], 0.1 + 0.8 - width, "SHOP-032 right end of the button bar")
        near(box.root.absPosition[2], 0.02 + (0.04 - height) * 0.5, "SHOP-032 centered in the button bar")
        -- neither: bottom right corner
        menu.buttonsPanel = nil
        ShopMenu.update(menu, 16)
        near(box.root.absPosition[1], 1 - width - 40 / 1920, "SHOP-032 corner x"); near(box.root.absPosition[2], 40 / 1080, "SHOP-032 corner y")

        -- hidden on pages that are neither tiles nor an item list
        menu.currentPage = El.new({name = "garage"})
        ShopMenu.update(menu, 16)
        eq(box.root.visible, false, "SHOP-031 hidden on other pages")
    ''')


@test
def test_shop_whole_shop_search():
    """Typing on a tile page lists results in the shop's item frame; going back clears the search."""
    env = Env(STORE, SCREENS)
    env.run('''
        local menu, frame = makeShop()
        local box = SearchablesShop.box
        local function shown()
            local items = {}
            for i, displayItem in ipairs(frame.shown) do items[i] = displayItem.storeItem end
            return names(items)
        end
        box:captureInput()
        typeInto(box, "f"); ShopMenu.update(menu, 16)
        eq(calls("ShopMenu.pushDetail"), 0, "SHOP-050 one letter does not search the whole shop")
        typeInto(box, "fendt"); ShopMenu.update(menu, 16)
        eq(calls("ShopMenu.pushDetail"), 1, "SHOP-050 the results open on top of the tile page")
        eq(shown(), "Fendt Former | 1050 Vario | 724 Vario", "SHOP-050 results in the item frame")
        eq(frame.categoryName, "SEARCHABLES", "SHOP-050 results category"); eq(frame.categoryTitle, "Search results: fendt", "SHOP-050 results title")
        eq(menu.currentDisplayItems, frame.shown, "SHOP-043 the menu's own list is what is shown")
        eq(box:getIsCapturing(), true, "SHOP-052 BOX-022 still typing after the page change"); eq(box.input.blockTime, 0, "SHOP-052 BOX-022 without the key delay")
        eq(box.countText:getText(), "3 found", "SHOP-044 BOX-013 count")

        typeInto(box, "fendt 1050"); ShopMenu.update(menu, 16)
        eq(shown(), "1050 Vario", "SHOP-051 results follow the typing"); eq(calls("ShopMenu.pushDetail"), 1, "SHOP-051 the results page is reused")
        typeInto(box, "hp>600"); ShopMenu.update(menu, 16)
        eq(shown(), "X9 1100", "SHOP-050 a filter alone is enough")

        -- deleting down to one letter closes the results but keeps what is typed
        typeInto(box, "f"); ShopMenu.update(menu, 16)
        eq(calls("ShopMenu.popDetail"), 1, "SHOP-051 results closed"); eq(box:getText(), "f", "SHOP-051 typed text kept")
        eq(SearchablesShop.isShowingResults, false, "SHOP-051 not showing results")

        -- the player goes back from the results: search cleared
        typeInto(box, "fendt"); ShopMenu.update(menu, 16)
        menu:popDetail()
        eq(box:getText(), "", "SHOP-053 going back clears the search"); eq(box.countText:getText(), "", "SHOP-053 and the count")

        -- another tab: cleared too
        typeInto(box, "krone"); ShopMenu.update(menu, 16)
        menu.currentPageId = 2
        ShopMenu.update(menu, 16)
        eq(box:getText(), "", "SHOP-053 another tab clears the search"); eq(SearchablesShop.isShowingResults, false, "SHOP-053 results state reset")
    ''')


@test
def test_shop_item_list_filter():
    """On an item list every list the game hands the frame is filtered, also when the game hands back a filtered one."""
    env = Env(STORE, SCREENS)
    env.run('''
        local menu, frame = makeShop()
        local box = SearchablesShop.box
        local full = {{storeItem = ITEM.fendt724}, {storeItem = ITEM.trailer}, {storeItem = ITEM.former}}
        menu.currentPage = frame
        menu.currentDisplayItems = full
        frame:setDisplayItems(full, "extra", 7)
        eq(frame.shown, full, "SHOP-040 QRY-004 nothing typed: the game's own list"); eq(frame.shownArgs[1], "extra", "SHOP-040 other arguments pass through")
        eq(box.countText:getText(), "", "SHOP-044 no count")

        typeInto(box, "tx"); ShopMenu.update(menu, 16)
        eq(#frame.shown, 1, "SHOP-040 SHOP-042 filtered"); eq(frame.shown[1], full[2], "SHOP-042 the trailer")
        eq(frame.shownArgs[2], 7, "SHOP-042 arguments kept for the refresh"); eq(box.countText:getText(), "1 of 3", "SHOP-044 count")
        eq(menu.currentDisplayItems, frame.shown, "SHOP-043 the menu's reference follows")

        -- the game refreshes with the list it was given last (the filtered one): still filtered from the full list
        typeInto(box, "fendt"); frame:setDisplayItems(frame.shown)
        eq(#frame.shown, 2, "SHOP-041 filtered from the full list, not from the filtered one"); eq(box.countText:getText(), "2 of 3", "SHOP-041 SHOP-044 count of the full list")
        typeInto(box, "zzz"); ShopMenu.update(menu, 16)
        eq(#frame.shown, 0, "SHOP-042 nothing matches"); eq(box.countText:getText(), "nothing found", "SHOP-044 nothing found")

        box.input.onEscPressedCallback()
        eq(frame.shown, full, "SHOP-042 BOX-014 Esc brings the full list back")
        -- the game may call it without a list
        frame:setDisplayItems(nil)
        eq(frame.shown, nil, "SHOP-045 no list: passed on untouched")
        -- the first entry can be printed for debugging
        print = function() end
        frame:setDisplayItems(full)
        eq(Searchables:consoleDumpItem(), "Done.", "CMD-004 searchablesDumpItem")
    ''')


@test
def test_shop_search_action_and_menu_buttons():
    """Ctrl+F is registered with the menu's buttons; while typing the menu's buttons wait until typing ends."""
    env = Env(STORE, SCREENS)
    env.run('''
        local menu = makeShop()
        local box = SearchablesShop.box
        ShopMenu.assignMenuButtonInfo(menu)
        eq(calls("ShopMenu.assignMenuButtonInfo"), 1, "SHOP-060 the game registers its buttons")
        eq(#EVENTS, 1, "SHOP-060 the Search action is registered"); eq(EVENTS[1].action, "SEARCHABLES_SEARCH", "SHOP-060 MOD-003 the action of modDesc.xml")
        eq(EVENTS[1].textVisible, false, "SHOP-060 without a button text"); eq(menu.customButtonEvents[1], 1, "SHOP-060 removed with the menu's own events")
        fireSearchAction()
        eq(box:getIsCapturing(), true, "SHOP-060 BOX-020 Ctrl+F puts the cursor in the box")

        -- while typing the input context is the text input's: wait
        ShopMenu.assignMenuButtonInfo(menu)
        eq(calls("ShopMenu.assignMenuButtonInfo"), 1, "BOX-040 buttons wait while typing"); eq(#EVENTS, 1, "SHOP-060 so does the Search action")
        typeInto(box, "fendt"); ShopMenu.update(menu, 16)
        box:releaseInput(); ShopMenu.update(menu, 16)
        eq(calls("ShopMenu.updateButtonsPanel"), 1, "BOX-040 buttons registered once typing ends")
        eq(Searchables.getRecentSearches("shop")[1], "fendt", "BOX-031 and the search is remembered")
        -- another menu's buttons are not held back
        box:captureInput()
        InGameMenu.assignMenuButtonInfo(InGameMenu.new())
        eq(calls("InGameMenu.assignMenuButtonInfo"), 1, "BOX-040 other menus are not held back")

        -- typing that ends without a held registration registers nothing
        box:releaseInput(); ShopMenu.update(menu, 16)
        box:captureInput(); ShopMenu.update(menu, 16); box:releaseInput(); ShopMenu.update(menu, 16)
        eq(calls("ShopMenu.updateButtonsPanel"), 1, "BOX-040 nothing held, nothing registered when typing ends")

        -- the action is missing (modDesc not loaded as expected): nothing registered, no error
        box:releaseInput()
        InputAction.SEARCHABLES_SEARCH = nil
        ShopMenu.assignMenuButtonInfo(menu)
        eq(#EVENTS, 1, "SHOP-060 no action, no event")
    ''')


@test
def test_construction_search():
    """Construction: every category and tab is filtered in place, the box sits under the item menu, closing resets."""
    env = Env(STORE)
    env.run('''
        local silo, bakery, cannery, fence = {storeItem = ITEM.silo}, {storeItem = ITEM.bakery}, {storeItem = ITEM.cannery}, {name = "Wooden Fence"}
        local tabA, tabB, tabC = {silo, bakery}, {cannery}, {fence}
        local screen = ConstructionScreen.new({name = "construction", items = {{tabA, tabB}, {tabC}}, menuEvents = {},
            menuBox = El.new({absPosition = {0.02, 0.3}, absSize = {0.2, 0.6}}), itemList = El.new()})
        g_gui.screens[ConstructionScreen] = El.new()
        StoreItemUtil.loadSpecsFromXML(ITEM.cannery)

        -- before the game built its lists there is nothing to search: box hidden
        ConstructionScreen.update(screen, 16)
        local box = SearchablesConstruction.box
        eq(box.root.visible, false, "BUILD-010 hidden until the lists are known")
        ConstructionScreen.rebuildData(screen)
        ConstructionScreen.update(screen, 16)
        eq(calls("ConstructionScreen.rebuildData"), 1, "BUILD-002 the game's rebuild still runs"); eq(box.root.visible, true, "BUILD-010 visible")
        local _, height = box:getSize()
        near(box.root.absPosition[1], 0.02, "BUILD-011 left edge of the item menu"); near(box.root.absPosition[2], 0.3 - 8 / 1080 - height, "BUILD-011 just under it")
        screen.menuBox.absPosition = {0.02, 0.02}
        ConstructionScreen.update(screen, 16)
        near(box.root.absPosition[2], 0.02 + 0.6 + 8 / 1080, "BUILD-011 no room below: above the menu")
        screen.menuBox:setVisible(false)
        ConstructionScreen.update(screen, 16)
        eq(box.root.visible, false, "BUILD-010 hidden with the item menu")
        screen.menuBox:setVisible(true)

        local function shown() return names(screen.items[1][1], "storeItem") == "" and 0 or #screen.items[1][1], #screen.items[1][2], #screen.items[2][1] end
        local function type(text) box.input:setText(text); ConstructionScreen.update(screen, 16) end
        type("bread")
        eq(screen.items[1][1][1], bakery, "BUILD-003 SHOP-002 the bakery makes bread"); eq(table.concat({shown()}, ","), "1,0,0", "BUILD-003 other tabs are empty")
        eq(box.countText:getText(), "1 of 4", "BUILD-003 count over all tabs"); eq(screen.itemList.reloads, 1, "BUILD-003 the list is redrawn")
        type("peas"); eq(table.concat({shown()}, ","), "0,1,0", "BUILD-003 SHOP-002 the cannery uses peas")
        type("storage"); eq(screen.items[1][1][1], silo, "BUILD-003 SHOP-001 by tab title")
        type("fence"); eq(table.concat({shown()}, ","), "0,0,1", "BUILD-003 SHOP-005 an entry without a store item, by name")
        type("$<100k"); eq(table.concat({shown()}, ","), "2,0,0", "BUILD-003 SHOP-010 price filter")
        type("$<100k -silo"); eq(screen.items[1][1][1], bakery, "BUILD-003 QRY-019 price filter and excluded word")

        -- the game rebuilds its lists while a search is typed (money changed): the new lists are filtered
        type("silo")
        screen.items = {{tabA, tabB}, {tabC}}
        ConstructionScreen.rebuildData(screen)
        eq(#screen.items[1][1], 1, "BUILD-004 new lists are filtered at once")

        -- Esc: full lists, the very same tables
        box.input.onEscPressedCallback()
        eq(screen.items[1][1], tabA, "BUILD-005 the game's own list is back"); eq(screen.items[2][1], tabC, "BUILD-005 in every tab")
        eq(box.countText:getText(), "", "BUILD-005 no count")
        -- closing the screen with a search: next visit starts with everything
        type("silo")
        box.root.onCloseCallback()
        eq(box:getText(), ""); eq(screen.items[1][1], tabA, "BUILD-006 closing resets the lists")

        -- end of typing: the screen registers its menu actions again; Ctrl+F is among them
        box:captureInput(); ConstructionScreen.update(screen, 16); box:releaseInput(); ConstructionScreen.update(screen, 16)
        eq(calls("ConstructionScreen.updateMenuState"), 1, "BUILD-020 BOX-041 menu actions restored after typing")
        ConstructionScreen.registerMenuActionEvents(screen)
        eq(EVENTS[1].action, "SEARCHABLES_SEARCH", "BUILD-021 Search action"); eq(screen.menuEvents[1], 1, "BUILD-021 removed with the screen's events")
        fireSearchAction()
        eq(box:getIsCapturing(), true, "BUILD-021 Ctrl+F focuses the box")

        -- a game patch changed how the lists are kept: one warning, search off, no error
        screen.items = {{"not a list"}}
        ConstructionScreen.rebuildData(screen); ConstructionScreen.rebuildData(screen)
        local warnings = 0
        for _, line in ipairs(LOG) do if line:find("not laid out as expected", 1, true) then warnings = warnings + 1 end end
        eq(warnings, 1, "BUILD-030 warned once")
        ConstructionScreen.update(screen, 16)
        eq(box.root.visible, false, "BUILD-030 box hidden")
        type("silo")
        eq(screen.items[1][1], "not a list", "BUILD-030 lists left alone")
        screen.items = nil
        ConstructionScreen.rebuildData(screen)
    ''')


@test
def test_controls_search():
    """Controls page: rows are read through the game's own cell filling and the list is remapped while searching."""
    env = Env()
    env.run('''
        local function cell(extra)
            local c = El.new({elements = {El.new({text = ""}), El.new({text = ""})}})
            for key, value in pairs(extra or {}) do c[key] = value end
            return c
        end
        local header, row = cell({isHeader = true}), cell()
        local list = El.new({elements = {header, row}, absPosition = {0.2, 0.1}, absSize = {0.6, 0.6}})
        local frame = InGameMenuSettingsFrame.new({name = "settings", controlsList = list, elements = {El.new()},
            categoryHeaderText = El.new({absPosition = {0.2, 0.85}, absSize = {0.3, 0.05}}),
            sections = {{title = "Vehicle", rows = {{"Cruise control", "KEY 3"}, {"Lights", "KEY F"}}},
                {title = "General", rows = {{"Pause", "KEY P"}, {"Search", "Left Ctrl + F"}}}}})
        list.dataSource = frame

        InGameMenuSettingsFrame.update(frame, 16)
        local box = SearchablesControls.box
        local width, height = box:getSize()
        near(box.root.absPosition[1], 0.2 + 0.6 - width, "CTRL-002 right end of the list"); near(box.root.absPosition[2], 0.85 + (0.05 - height) * 0.5, "CTRL-002 level with the title")
        eq(frame:getNumberOfSections(list), 2, "CTRL-012 unfiltered")

        local function type(text) box.input:setText(text); InGameMenuSettingsFrame.update(frame, 16) end
        local function rows()
            local lines = {}
            for section = 1, frame:getNumberOfSections(list) do
                for index = 1, frame:getNumberOfItemsInSection(list, section) do
                    local target = cell()
                    frame:populateCellForItemInSection(list, section, index, target)
                    table.insert(lines, frame:getTitleForSectionHeader(list, section) .. ": " .. target.elements[1].text)
                end
            end
            return table.concat(lines, " | ")
        end
        type("ctrl")
        eq(rows(), "General: Search", "CTRL-010 by key"); eq(box.countText:getText(), "1 of 4", "CTRL-013 count"); eq(list.reloads, 1, "CTRL-013 list reloaded")
        eq(header.elements[1].text, "", "CTRL-010 the header cell is not used for reading rows")
        type("vehicle"); eq(rows(), "Vehicle: Cruise control | Vehicle: Lights", "CTRL-010 CTRL-011 by section")
        type("CRUISE control"); eq(rows(), "Vehicle: Cruise control", "CTRL-010 by action name")
        type("key -lights"); eq(rows(), "Vehicle: Cruise control | General: Pause", "CTRL-011 excluded word")
        type("zzz"); eq(rows(), "", "CTRL-011 nothing"); eq(box.countText:getText(), "nothing found", "CTRL-013 nothing found")
        eq(frame:populateCellForItemInSection(list, 3, 1, cell()), nil, "CTRL-012 a row the filter does not have: nothing, no error")

        -- a key was changed: the page rebuilds its list, rows are read again and the search stays
        type("f5")
        frame.sections[1].rows[2][2] = "KEY F5"
        InGameMenuSettingsFrame.setupControlsView(frame)
        eq(rows(), "Vehicle: Lights", "CTRL-014 rows read again after the page rebuilt its list")

        type(""); eq(rows(), "Vehicle: Cruise control | Vehicle: Lights | General: Pause | General: Search", "CTRL-012 empty box: everything")
        eq(box.countText:getText(), "", "CTRL-013 no count")
        -- a filter only (no words) does not filter controls
        type("hp>200"); eq(frame:getNumberOfSections(list), 2, "CTRL-011 spec filters mean nothing here")
        -- leaving the menu resets
        type("pause"); box.root.onCloseCallback()
        eq(box:getText(), ""); eq(SearchablesControls.mapping, nil, "CTRL-015 closing resets the filter")

        -- pages of the settings frame without a controls list get no box; an empty list is left unfiltered
        SearchablesControls.delete()
        InGameMenuSettingsFrame.update(InGameMenuSettingsFrame.new({name = "general settings"}), 16)
        eq(SearchablesControls.box, nil, "CTRL-001 no box without a controls list")
        frame.sections = {{title = "Vehicle", rows = {}}}
        InGameMenuSettingsFrame.update(frame, 16)
        SearchablesControls.box.input:setText("lights"); InGameMenuSettingsFrame.update(frame, 16)
        eq(SearchablesControls.mapping, nil, "CTRL-016 no rows to read: unfiltered")
    ''')


@test
def test_map_search_box():
    """Map: a box per full screen map, the search runs once typing pauses, results list, clicks, quick find."""
    env = Env(STORE, WORLD)
    env.run('''
        gameClass("MapFrame")
        local frame = MapFrame.new({name = "mapFrame", elements = {El.new()}})
        local ingameMap = {worldCenterOffsetX = 1024, worldCenterOffsetZ = 1024, worldSizeX = 2048, worldSizeZ = 2048,
            mapExtensionScaleFactor = 1, mapExtensionOffsetX = 0, mapExtensionOffsetZ = 0,
            layout = {getMapObjectPosition = function(self, x, z) return x, 1 - z, 0, true end}}
        local map = IngameMapElement.new({target = frame, absPosition = {0.1, 0.1}, absSize = {0.8, 0.8}, ingameMap = ingameMap})
        local small = IngameMapElement.new({target = MapFrame.new({elements = {El.new()}}), absPosition = {0, 0}, absSize = {0.2, 0.2}})

        IngameMapElement.update(small, 16)
        eq(next(WheresMyStuffMapSearch.boxes), nil, "MAP-001 small preview maps get no box")
        IngameMapElement.update(map, 16)
        local box = WheresMyStuffMapSearch.boxes[frame]
        eq(calls("IngameMapElement.update"), 2, "MAP-001 the game's update still runs")
        eq(frame.elements[1].elements[1], box.root, "MAP-001 BOX-001 the box is in the map frame's view")
        local width, height = box:getSize()
        near(box.root.absPosition[1], 0.1 + 0.4 - width * 0.5, "MAP-002 centered on the map"); near(box.root.absPosition[2], 0.9 - 110 / 1080 - height, "MAP-002 at its top")

        -- the search waits until typing pauses
        box.input:setText("wool"); IngameMapElement.update(map, 16)
        eq(#WheresMyStuff.hotspots, 0, "MAP-010 not searched on the key press")
        g_time = g_time + WheresMyStuffMapSearch.SEARCH_DELAY
        IngameMapElement.update(map, 16)
        eq(#WheresMyStuff.hotspots, 2, "MAP-010 searched after the pause"); eq(box.countText:getText(), "2 found", "MAP-010 count")

        -- arrows and the list of the nearest results
        IngameMapElement.draw(map)
        eq(calls("IngameMapElement.draw"), 1, "MAP-020 the game's draw still runs"); eq(calls("overlayRender"), 2, "MAP-020 an arrow per result")
        eq(#box.listRows, 2, "MAP-030 list rows")
        eq(table.concat(DRAWN, "|"), "10 m|1. Wool (Pallet) - 500 L|20 m|2. Wool (Pallet) - 1,500 L", "MAP-030 distance and name per row")
        near(WheresMyStuffMapSearch.getArrowSize(1, 0), 160, "MAP-021 arrows start big"); near(WheresMyStuffMapSearch.getArrowSize(1, 900), 40, "MAP-021 and shrink")
        near(WheresMyStuffMapSearch.getArrowSize(3, 80), 160, "MAP-021 later arrows start later")
        local x, y, visible = WheresMyStuffMapSearch.worldToScreen(ingameMap, 0, 1024)
        near(x, 0.5, "MAP-023 world to map x"); near(y, 0, "MAP-023 world to map y")

        -- a click on a row pans there, a double click also sets the navigation target; other clicks go to the map
        local row = box.listRows[2]
        local cx, cy = row.x + 0.01, row.y + row.height * 0.5
        eq(IngameMapElement.mouseEvent(map, cx, cy, true, false, Input.MOUSE_BUTTON_LEFT, false), true, "MAP-031 mouse down on a row is used")
        eq(IngameMapElement.mouseEvent(map, cx, cy, false, true, Input.MOUSE_BUTTON_LEFT, false), true, "MAP-031 mouse up on a row is used")
        eq(map.pannedTo, WheresMyStuff.hotspots[2], "MAP-031 the map pans to the result"); eq(MAP_TARGET, nil, "MAP-031 one click: no target yet")
        IngameMapElement.mouseEvent(map, cx, cy, false, true, Input.MOUSE_BUTTON_LEFT, false)
        eq(MAP_TARGET, WheresMyStuff.hotspots[2], "MAP-031 double click: navigation target")
        eq(IngameMapElement.mouseEvent(map, 0.5, 0.05, false, true, Input.MOUSE_BUTTON_LEFT, false), "game", "MAP-031 clicks on the map go to the game")
        eq(calls("IngameMapElement.mouseEvent"), 1, "MAP-031 exactly that one")

        -- Enter searches at once and centers on the nearest
        box.input:setText("fendt"); IngameMapElement.update(map, 16)
        box.input.onEnterPressedCallback()
        eq(#WheresMyStuff.hotspots, 1, "MAP-011 BOX-015 Enter does not wait"); eq(map.pannedTo, WheresMyStuff.hotspots[1], "MAP-011 and centers the map on the nearest")
        -- Esc: markers gone
        box.input.onEscPressedCallback()
        g_time = g_time + WheresMyStuffMapSearch.SEARCH_DELAY
        IngameMapElement.update(map, 16)
        eq(#WheresMyStuff.hotspots, 0, "MAP-012 an empty box removes the markers"); eq(box.countText:getText(), "", "MAP-012 and the count")
        -- a spectator has no farm: no search, no error
        g_currentMission.getFarmId = function() return nil end
        box.input:setText("wool"); IngameMapElement.update(map, 16); box.input.onEnterPressedCallback()
        eq(#WheresMyStuff.hotspots, 0, "MAP-012 no farm, no search")
        g_currentMission.getFarmId = function() return 1 end
        -- a player who leaves their farm doesn't keep its markers and count
        box.input:setText("wool "); IngameMapElement.update(map, 16); box.input.onEnterPressedCallback()
        eq(#WheresMyStuff.hotspots, 2, "MAP-012 the farm's markers"); eq(box.countText:getText(), "2 found", "MAP-012 and its count")
        g_currentMission.getFarmId = function() return FarmManager.SPECTATOR_FARM_ID end
        box.input:setText("wool pallet"); IngameMapElement.update(map, 16); box.input.onEnterPressedCallback()
        eq(#WheresMyStuff.hotspots, 0, "MAP-012 no farm: the old markers are removed")
        eq(box.countText:getText(), "", "MAP-012 no farm: and the count")
        eq(WheresMyStuff.searchQuery, nil, "MAP-012 no farm: no search is marked")
        g_currentMission.getFarmId = function() return 1 end
        box.input:setText(""); IngameMapElement.update(map, 16); box.input.onEnterPressedCallback()

        -- the map closed: its box hides with it
        g_time = g_time + 1000
        box.root:update(16)
        eq(box.root.visible, false, "MAP-003 hidden when its map stops updating")
        IngameMapElement.update(map, 16)
        eq(box.root.visible, true, "MAP-003 back with the map")

        -- Ctrl+F on the map, and while walking (quick find: opens the map with the cursor in the box)
        IngameMapElement.registerActionEvents(map)
        fireSearchAction()
        eq(box:getIsCapturing(), true, "MAP-040 Ctrl+F on the map")
        box:releaseInput()
        g_inGameMenu = InGameMenu.new({pageMapOverview = frame})
        PlayerInputComponent.registerGlobalPlayerActionEvents({}, "onFoot")
        eq(calls("PlayerInputComponent.registerGlobalPlayerActionEvents"), 1, "MAP-041 the game's registration still runs")
        g_inputBinding.lastInputMode = GS_INPUT_HELP_MODE_GAMEPAD
        fireSearchAction()
        eq(calls("changeScreen"), 0, "MAP-041 not from a controller")
        g_inputBinding.lastInputMode = GS_INPUT_HELP_MODE_KEYBOARD
        fireSearchAction()
        eq(CHANGED_SCREEN, InGameMenu, "MAP-041 opens the in-game menu"); eq(g_inGameMenu.wentToPage, frame, "MAP-041 on the map page")
        IngameMapElement.update(map, 16)
        eq(box:getIsCapturing(), true, "MAP-041 with the cursor in the search box")

        -- a new box shows the search that is still marked
        WheresMyStuff.runSearch("wool", 1)
        WheresMyStuffMapSearch.delete()
        eq(next(WheresMyStuffMapSearch.boxes), nil, "MOD-013 boxes deleted")
        IngameMapElement.update(map, 16)
        eq(WheresMyStuffMapSearch.boxes[frame]:getText(), "wool", "MAP-004 the last search is shown again")
        eq(WheresMyStuffMapSearch.boxes[frame].countText:getText(), "2 found", "MAP-004 with its count")
        eq(WheresMyStuffMapSearch.boxes[frame].clearIcon.visible, true, "MAP-004 with the X to clear it")
        eq(WheresMyStuffMapSearch.boxes[frame].penIcon.visible, false, "MAP-004 and without the pen")
    ''')


# ================================================================================================ 4. loading and hooks
HOOKS = ["Gui.update", "Gui.draw", "Gui.mouseEvent", "HelpLineManager.loadMapData", "ShopMenu.update", "ShopMenu.popDetail",
         "ShopMenu.assignMenuButtonInfo", "InGameMenu.assignMenuButtonInfo", "ShopItemsFrame.setDisplayItems",
         "ConstructionScreen.rebuildData", "ConstructionScreen.update", "ConstructionScreen.registerMenuActionEvents",
         "InGameMenuSettingsFrame.update", "InGameMenuSettingsFrame.setupControlsView",
         "PlayerInputComponent.registerGlobalPlayerActionEvents", "IngameMapElement.draw", "IngameMapElement.update",
         "IngameMapElement.mouseEvent", "IngameMapElement.registerActionEvents"]


@test
def test_scripts_load_and_hooks_register():
    """Every script of modDesc.xml loads against the stubs and replaces the game functions it hooks."""
    check([s for s in SCRIPTS if not os.path.exists(os.path.join(ROOT, s))], [], "MOD-002 scripts in modDesc.xml that do not exist")
    check(len(SCRIPTS), 8, "MOD-002 number of scripts in modDesc.xml")
    assert SCRIPTS.index("scripts/Searchables.lua") == 0, "MOD-002 Searchables.lua (the shared core) must load first"
    assert SCRIPTS.index("scripts/WheresMyStuffHotspot.lua") < SCRIPTS.index("scripts/WheresMyStuff.lua")
    env = Env(load=False)
    G = env.lua.globals()
    before = {hook: G[hook.split(".")[0]][hook.split(".")[1]] for hook in HOOKS}
    env.load_scripts()
    check([h for h in HOOKS if G[h.split(".")[0]][h.split(".")[1]] == before[h]], [], "MOD-010 game functions that were not hooked")
    env.run('''
        for _, name in ipairs({"Searchables", "SearchablesSearchBox", "SearchablesShop", "SearchablesConstruction", "SearchablesControls",
            "WheresMyStuffHotspot", "WheresMyStuff", "WheresMyStuffMapSearch"}) do
            eq(type(_G[name]), "table", "global " .. name)
        end
        eq(#LISTENERS, 2, "MOD-002 mod event listeners"); eq(LISTENERS[1], Searchables, "MOD-002 Searchables listens"); eq(LISTENERS[2], WheresMyStuff, "MOD-002 WheresMyStuff listens")
        eq(#LOG, 0, "MOD-010 nothing logged while loading: " .. table.concat(LOG, "; "))
        -- the help chapter is added after the map's own help
        eq(HelpLineManager.loadMapData(HelpLineManager.new()), true, "MOD-020 the game's result is passed on")
        eq(HELP_LOADED, Searchables.HELP_FILENAME, "MOD-020 help file loaded")
    ''')
    # the files the scripts point at are in the mod
    for name in ("Searchables.PROFILES_FILENAME", "Searchables.SEARCH_BOX_FILENAME", "Searchables.HELP_FILENAME",
                 "WheresMyStuffMapSearch.ARROW_ICON", "WheresMyStuffHotspot.ICON"):
        assert os.path.exists(env.lua.eval(name)), "MOD-011 MOD-020 MAP-020 MARK-003 %s points at a file that is not in the mod: %s" % (name, env.lua.eval(name))


@test
def test_lifecycle():
    """loadMap / update / deleteMap: profiles, console commands, specs read one item per frame."""
    env = Env(STORE)
    env.run('''
        for _, listener in ipairs(LISTENERS) do listener:loadMap("map") end
        eq(PROFILES_LOADED, Searchables.PROFILES_FILENAME, "MOD-011 GUI profiles loaded")
        local count = 0
        for name, command in pairs(CONSOLE) do
            count = count + 1
            eq(type(command.target[command.functionName]), "function", "console command " .. name .. " -> " .. command.functionName)
        end
        eq(count, 13, "CMD-001 CMD-010 console commands")
        eq(CONSOLE.searchablesMove.target, Searchables, "CMD-001 searchables commands"); eq(CONSOLE.wmsFind.target, WheresMyStuff, "CMD-010 wms commands")

        -- specs of vehicles and buildings are read in the background, one file per frame
        local withoutSpecs = 0
        for _, storeItem in ipairs(STORE_ITEMS) do
            if storeItem.species ~= StoreSpecies.HANDTOOL and storeItem.specs == nil then withoutSpecs = withoutSpecs + 1 end
        end
        eq(withoutSpecs >= 3, true, "the test shop has items without specs")
        Searchables:update(16)
        eq(calls("loadSpecs"), 1, "MOD-012 one item per frame")
        for _ = 1, 20 do Searchables:update(16) end
        eq(calls("loadSpecs"), withoutSpecs, "MOD-012 every vehicle and building without specs, once (also the ones that can't be read)")
        eq(Searchables.isPreloadDone, true, "MOD-012 then it stops")
        eq(ITEM.cannery.specs ~= nil, true, "MOD-012 specs are there for searching")

        eq(Searchables:consoleDumpUi(), "No screen is open. Open the shop or construction screen first (the console works on top of it).", "CMD-003 searchablesDumpUi without a screen")
        for i = #LISTENERS, 1, -1 do LISTENERS[i]:deleteMap() end
        eq(next(CONSOLE), nil, "CMD-001 CMD-010 console commands removed")
    ''')


@test
def test_dedicated_server():
    """On a dedicated server (no GUI) loading and the lifecycle run without touching menus."""
    env = Env(STORE, WORLD, before="g_dedicatedServer = {}; g_gui = nil", without=["g_cameraManager"])
    env.run('''
        g_cameraManager = nil
        for _, listener in ipairs(LISTENERS) do listener:loadMap("map") end
        eq(PROFILES_LOADED, nil, "MOD-015 no GUI profiles")
        for _ = 1, 5 do Searchables:update(16) end
        eq(calls("loadSpecs"), 0, "MOD-015 no background reading of specs")
        -- console searches still work (without a camera: unsorted)
        print = function() end
        eq(WheresMyStuff:consoleFind("wool"), "2 match(es) for 'wool', marked on the map. Use 'wmsTarget <number>' to navigate to one.", "MOD-015 CMD-019 wmsFind")
        for i = #LISTENERS, 1, -1 do LISTENERS[i]:deleteMap() end
    ''')
    # a dedicated server that has a GUI object all the same: still nothing styled
    env = Env(STORE, WORLD, before="g_dedicatedServer = {}")
    env.run('''
        for _, listener in ipairs(LISTENERS) do listener:loadMap("map") end
        eq(PROFILES_LOADED, nil, "MOD-015 no GUI profiles on a dedicated server, also with a GUI object")
        eq(calls("loadProfiles"), 0, "MOD-015 the profiles are not loaded")
        for i = #LISTENERS, 1, -1 do LISTENERS[i]:deleteMap() end
    ''')


@test
def test_loads_when_game_classes_are_missing():
    """A game patch removed or renamed a class: the scripts still load, say so in the log and the rest works."""
    cases = {
        "Gui": None, "HelpLineManager": None, "InGameMenu": None, "PlayerInputComponent": None,
        "ShopMenu": "Shop menu not found", "ShopItemsFrame": "Shop menu not found", "ShopCategoriesFrame": "Shop menu not found",
        "ConstructionScreen": "Construction screen not found", "InGameMenuSettingsFrame": "Controls settings page not found",
        "IngameMapElement": "In-game map not found",
    }
    for name, warning in cases.items():
        env = Env(STORE, WORLD, without=[name])
        try:
            if warning is not None:
                assert env.lua.globals().logged(warning), "MOD-014 no warning in the log"
            warnings = [line for line in env.lua.eval("LOG").values() if line.startswith("warning")]
            check(len(warnings), 0 if warning is None else 1, "MOD-014 warnings in the log")
            env.run('''
                for _, listener in ipairs(LISTENERS) do listener:loadMap("map") end
                Searchables:update(16)
                eq(#WheresMyStuff.runSearch("wool", 1), 2, "MOD-014 the map search itself still works")
                eq(Searchables.matchesStoreItem(ITEM.fendt724, Searchables.parseQuery("fendt hp>200")), true, "MOD-014 the shop search logic too")
                for i = #LISTENERS, 1, -1 do LISTENERS[i]:deleteMap() end
            ''')
        except Exception as ex:
            raise AssertionError("without %s: %s" % (name, ex))
    # all of them at once
    env = Env(without=list(cases))
    check(len([line for line in env.lua.eval("LOG").values() if line.startswith("warning")]), 4, "MOD-014 warnings without any GUI class")
    # a settings page class without the list functions (the page was rebuilt): same warning, no hook
    env = Env(before="InGameMenuSettingsFrame.populateCellForItemInSection = nil")
    assert env.lua.globals().logged("Controls settings page not found"), "MOD-014 no warning for a settings page without list functions"


# ================================================================================================ 5. spec details
# Tests added with docs/specs: every message starts with the requirement IDs it checks.
@test
def test_shop_item_text_details():
    """Raw brand name, DLC title, every product spec of a building and every way it lists products; mod items."""
    env = Env(STORE)
    env.run('''
        local function has(item, search) return Searchables.matchesStoreItem(item, Searchables.parseQuery(search)) end
        local seeder = {name = "Seeder 3000", brandNameRaw = "RAWBRAND", dlcTitle = "Pumps DLC", species = StoreSpecies.VEHICLE,
            xmlFilename = "seeder.xml", price = 1}
        eq(has(seeder, "rawbrand seeder"), true, "SHOP-001 raw brand name")
        eq(has(seeder, "pumps dlc"), true, "SHOP-001 DLC title")
        eq(has(seeder, "silos"), false, "SHOP-001 not another category")
        -- every product spec, listed as a name, an index, {NAME = true} or a fill type
        local hub = {name = "Trade Hub", species = StoreSpecies.PLACEABLE, xmlFilename = "hub.xml", price = 1, specs = {
            sellingStationFillTypes = {"WHEAT"}, buyingStationFillTypes = {FillType.LIME}, animalFoodFillTypes = {STRAW = true},
            objectStorageFillTypes = {FILL_TYPES[FillType.WOOL]}, prodPointInputFillTypes = {MILK = true}}}
        eq(has(hub, "wheat"), true, "SHOP-002 what its selling station takes (a name)")
        eq(has(hub, "lime"), true, "SHOP-002 what its buying station takes (an index)")
        eq(has(hub, "straw"), true, "SHOP-002 animal food ({NAME = true})")
        eq(has(hub, "wool"), true, "SHOP-002 object storage (a fill type)")
        eq(has(hub, "milk"), false, "SHOP-002 a fill type the game does not know adds nothing")
        eq(has(hub, "flour"), false, "SHOP-002 only its own products")
        -- a vehicle with the same specs is not found by them
        local truck = {name = "Truck", species = StoreSpecies.VEHICLE, xmlFilename = "truck.xml", price = 1, functions = {"Hauls bread"},
            specs = {sellingStationFillTypes = {"WHEAT"}}}
        eq(has(truck, "wheat"), false, "SHOP-002 vehicles are not found by products")
        eq(has(truck, "hauls"), false, "SHOP-002 nor by description lines")
        -- a mod the mod manager does not know: still "mod"
        local modItem = {name = "Odd Thing", species = StoreSpecies.VEHICLE, xmlFilename = "odd.xml", price = 1, isMod = true,
            customEnvironment = "FS25_Unknown"}
        eq(has(modItem, "mod"), true, "SHOP-003 'mod' without the mod's details")
        eq(has(modItem, "-mod"), false, "SHOP-003 '-mod' hides it")
    ''')


@test
def test_shop_spec_value_details():
    """Capacity of 0 or endless, power needed per configuration or base..max, 0 power needed, top speed first, hand tools."""
    env = Env(STORE)
    env.run('''
        local function has(item, search) return Searchables.matchesStoreItem(item, Searchables.parseQuery(search)) end
        local function vehicle(name, specs) return {name = name, species = StoreSpecies.VEHICLE, xmlFilename = name .. ".xml", price = 1, specs = specs} end
        eq(has(vehicle("v1", {capacity = {0, 0}}), "l<100"), false, "SHOP-011 a capacity of 0 counts as none")
        eq(has(vehicle("v2", {capacity = {math.huge, math.huge}}), "l>1"), false, "SHOP-011 an endless capacity counts as none")
        eq(has(vehicle("v3", {capacity = 500}), "l=500"), true, "SHOP-011 a single capacity value")
        -- power needed in kW, 1 kW is 1.36 hp in the stubs' g_i18n:getPower
        local configs = vehicle("v4", {neededPower = {config = {[1] = 50, [2] = 100}, base = 10}})
        eq(has(configs, "needhp>130"), true, "SHOP-013 the strongest configuration (136 hp)")
        eq(has(configs, "needhp<70"), true, "SHOP-013 the weakest configuration (68 hp)")
        eq(has(configs, "needhp<60"), false, "SHOP-013 configurations, not the base value")
        local baseMax = vehicle("v5", {neededPower = {base = 40, maxPower = 80}})
        eq(has(baseMax, "needhp>100"), true, "SHOP-013 up to maxPower (108.8 hp)")
        eq(has(baseMax, "needhp<50"), false, "SHOP-013 from base (54.4 hp)")
        eq(has(vehicle("v6", {neededPower = {base = 0}}), "needhp<1000"), false, "SHOP-013 0 counts as none")
        eq(has(vehicle("v7", {neededPower = 5}), "needhp<1000"), false, "SHOP-013 not a table: none")
        -- width without minWidth, top speed before the working speed limit
        eq(has(vehicle("v8", {workingWidth = {width = 6}}), "width=6"), true, "SHOP-012 width without minWidth")
        eq(has(vehicle("v9", {workingWidth = {}}), "width>0"), false, "SHOP-012 no width value: none")
        eq(has(vehicle("v10", {maxSpeed = 40, speedLimit = 10}), "kph>30"), true, "SHOP-012 the top speed comes first")
        eq(has(vehicle("v11", {}), "kph>0"), false, "SHOP-012 no speed: none")
        -- hand tools only have a price; nothing is read for them
        local before = calls("loadSpecs")
        eq(has(ITEM.chainsaw, "$<1000"), true, "SHOP-010 a hand tool's price")
        eq(has(ITEM.chainsaw, "hp>=0"), false, "SHOP-010 a hand tool has no horsepower")
        eq(calls("loadSpecs"), before, "SHOP-010 SHOP-014 no specs read for a hand tool")
        -- a building's specs are never read for spec values either
        eq(has(ITEM.cannery, "t<100"), false, "SHOP-010 a building has no weight")
        eq(calls("loadSpecs"), before, "SHOP-010 no specs read for a building's spec value")
    ''')


@test
def test_shop_display_items_until_map_left():
    """The display items of whole-shop results are reused while typing and made again after the map was left."""
    env = Env(STORE)
    env.run('''
        SearchablesShop.findDisplayItems(Searchables.parseQuery("fendt"))
        local made = calls("makeDisplayItem")
        eq(made, 3, "SHOP-022 one display item per found item")
        SearchablesShop.findDisplayItems(Searchables.parseQuery("fendt 724"))
        eq(calls("makeDisplayItem"), made, "SHOP-022 reused while typing")
        Searchables:deleteMap()
        SearchablesShop.findDisplayItems(Searchables.parseQuery("fendt"))
        eq(calls("makeDisplayItem"), made + 3, "SHOP-022 MOD-013 made again after the map was left")
    ''')


@test
def test_shop_box_and_results_details():
    """Placeholder, pages, the results' category, details and selection, the 2-character rule, going back from a list."""
    env = Env(STORE, SCREENS)
    env.run('''
        ShopMenu.DETAILS = {VEHICLE = 7}
        ShopMenu.SLICE_ID = {VEHICLES = 3}
        local menu, frame = makeShop()
        local box = SearchablesShop.box
        eq(box.placeholder:getText(), "Search the shop...", "SHOP-030 placeholder")

        -- the 2-character rule counts the words with the spaces between them; left-out words alone do not count
        typeInto(box, "-mod"); ShopMenu.update(menu, 16)
        eq(calls("ShopMenu.pushDetail"), 0, "SHOP-050 left-out words alone do not search the whole shop")
        typeInto(box, "a b"); ShopMenu.update(menu, 16)
        eq(calls("ShopMenu.pushDetail"), 1, "SHOP-050 two one-letter words are long enough")
        typeInto(box, "  fendt  "); ShopMenu.update(menu, 16)
        eq(frame.categoryTitle, "Search results: fendt", "SHOP-050 the title has the typed text, trimmed")
        eq(menu.currentCategoryName, "misc", "SHOP-050 the menu's category while results show")
        eq(menu.currentItemDetailsType, 7, "SHOP-050 the vehicle details")
        eq(calls("ShopItemsFrame.resetListSelection") >= 2, true, "SHOP-050 the selection starts at the top on every change")
        eq(box.countText:getText(), "3 found", "SHOP-044 BOX-013 whole-shop results: everything shown")

        -- the item list page is recognized by the menu's own page and by its class
        menu.currentPage = frame
        ShopMenu.update(menu, 16)
        eq(box.root.visible, true, "SHOP-031 visible on the menu's item details page")
        menu.currentPage = ShopItemsFrame.new({name = "another items frame"})
        ShopMenu.update(menu, 16)
        eq(box.root.visible, true, "SHOP-031 visible on any ShopItemsFrame")
        menu.currentPage = {name = "a page object without a class"}
        ShopMenu.update(menu, 16)
        eq(box.root.visible, false, "SHOP-031 hidden on another page")

        -- going back from a category list (not the results) clears the search too
        SearchablesShop.isShowingResults = false
        menu.currentPage = frame
        local full = {{storeItem = ITEM.fendt724}, {storeItem = ITEM.trailer}}
        frame:setDisplayItems(full)
        typeInto(box, "tx"); ShopMenu.update(menu, 16)
        eq(box.countText:getText(), "1 of 2", "SHOP-044 count on a list")
        menu:popDetail()
        eq(box:getText(), "", "SHOP-053 going back from a list clears the search")
        eq(box.countText:getText(), "", "SHOP-053 and the count")
        -- another menu's popDetail does nothing to this box
        typeInto(box, "tx")
        SearchablesShop.onPopDetail(ShopMenu.new({name = "other shop"}))
        eq(box:getText(), "tx", "SHOP-053 only this menu's going back clears it")
    ''')


@test
def test_search_box_layout_values():
    """gui/searchBox.xml and gui/searchablesProfiles.xml: input size, text size, limits, icons."""
    box = ET.parse(os.path.join(ROOT, "gui", "searchBox.xml")).getroot()
    text_input = box.find(".//TextInput")
    check(text_input.get("id"), "searchablesInput", "BOX-003 the text input's id")
    check(text_input.get("maxCharacters"), "40", "BOX-003 at most 40 characters")
    check(text_input.get("applyProfanityFilter"), "false", "BOX-003 no profanity filter")
    check(text_input.get("enterWhenClickOutside"), "true", "BOX-003 a click outside ends the typing like Enter")
    icons = {e.get("id"): e.get("profile") for e in text_input.iter("Bitmap") if e.get("id")}
    check(icons, {"searchablesIconBox": "fs25_textInputIconBox", "searchablesPenIcon": "fs25_textInputIcon",
                  "searchablesClearIcon": "searchablesClearIcon"}, "BOX-003 the icon box with the pen and the X")
    profiles = {e.get("name"): e for e in ET.parse(os.path.join(ROOT, "gui", "searchablesProfiles.xml")).getroot().iter("Profile")}

    def value(profile, tag):
        node = profiles[profile].find(tag)
        return None if node is None else node.get("value")
    check(value("searchablesBox", "size"), "320px 31px", "BOX-003 the box is 320 x 31 px")
    check(value("searchablesInput", "size"), "320px 31px", "BOX-003 the text input is 320 x 31 px")
    check(value("searchablesInput", "textSize"), "16px", "BOX-003 16 px text")
    check(value("searchablesInput", "maxCharacters"), "40", "BOX-003 at most 40 characters (profile)")
    check(value("searchablesClearIcon", "imageSliceId"), "gui.cross", "BOX-003 the X is gui.cross")
    env = Env()
    check(env.lua.eval("SearchablesSearchBox.ICON_BOX_WIDTH"), 31, "BOX-004 the icon box sticks out 31 px")


@test
def test_search_box_typing_details():
    """Enter hands the text on after the change, focus keeps the key delay, the owner hears when typing ends."""
    env = Env()
    env.run('''
        local view = El.new()
        local screen = ShopMenu.new({name = "screen"})
        g_gui.screens[ShopMenu] = view
        local events = {}
        local box = SearchablesSearchBox.new(screen, nil, function(text) table.insert(events, "changed:" .. text) end)
        eq(box.placeholder:getText(), "Search...", "BOX-010 the default placeholder")
        box.onEnterPressed = function(text) table.insert(events, "enter:" .. text) end
        local ended = 0
        box.onCaptureEnded = function() ended = ended + 1 end

        -- a fresh focus keeps the text input's key delay (the hotkey is not typed)
        box:focus()
        eq(box.input.blockTime, nil, "BOX-022 a fresh start keeps the key delay")
        box:releaseInput(); box.input.blockTime = nil
        box:captureInput(true)
        eq(box.input.blockTime, 0, "BOX-022 picking up again after a page change: no delay")
        box:update()
        -- Enter: the change first, then the text
        box.input:setText("wool")
        box.input.onEnterPressedCallback()
        eq(table.concat(events, "|"), "changed:wool|enter:wool", "BOX-015 Enter tells the change, then hands the text on")
        box.input.onEnterPressedCallback()
        eq(table.concat(events, "|"), "changed:wool|enter:wool|enter:wool", "BOX-015 no second change for the same text")
        -- the end of typing is told once
        box:releaseInput(); box:update(); box:update()
        eq(ended, 1, "BOX-041 the owner is told once when typing ends")
        -- the placeholder hides while typing even in an empty box
        box:reset(); box:captureInput(); box:update()
        eq(box.placeholder.visible, false, "BOX-010 no placeholder while typing")
        eq(box:hasText(), false, "BOX-016 reset empties the box")
        -- the X ignores clicks while the box is empty or hidden, and other buttons
        local x, y = box.iconBox.absPosition[1] + 0.001, box.iconBox.absPosition[2] + 0.001
        eq(box:onClearMouseEvent(x, y, false, true, Input.MOUSE_BUTTON_LEFT), false, "BOX-014 the X does nothing in an empty box")
        box.input:setText("hay")
        eq(box:onClearMouseEvent(x, y, false, true, 2), false, "BOX-014 only the left mouse button")
        box.root:setVisible(false)
        eq(box:onClearMouseEvent(x, y, false, true, Input.MOUSE_BUTTON_LEFT), false, "BOX-014 not while hidden")
        eq(box:getText(), "hay", "BOX-014 nothing cleared")
        -- deleting after the game deleted the screen: nothing happens
        box.root.parent = nil
        box:delete()
        eq(SearchablesSearchBox.instances[box], nil, "BOX-005 a deleted box is forgotten")
    ''')


@test
def test_recent_list_drawing():
    """The recent searches list: where it is, its sizes and colors, the hovered row, no list without a recent key."""
    env = Env()
    env.run('''
        local screen = ShopMenu.new({name = "screen", elements = {El.new()}})
        local box = SearchablesSearchBox.new(screen, nil, nil)
        box:setPosition(0.4, 0.8)
        Searchables.recentSearches.shop = {"fendt", "hp>200"}
        box:captureInput()
        Gui.draw(g_gui)
        eq(#RECTS, 0, "BOX-033 no list without a recent key")
        box.recentKey = "shop"
        Gui.draw(g_gui)
        local rowH, textSize, gap = 24 / 1080, 15 / 1080, 6 / 1080
        local width = box:getSize()
        eq(rgba(RECTS[1].color), "0,0,0,0.8", "BOX-033 black background at 80%")
        near(RECTS[1].h, 3 * rowH, "BOX-033 a 24 px row for the title and each search")
        near(RECTS[1].y + RECTS[1].h, 0.8 - gap, "BOX-033 6 px under the box")
        near(RECTS[1].w, width, "BOX-033 as wide as the box")
        eq(RENDERED[1].text, "Recent searches", "BOX-033 the title first")
        eq(rgba(RENDERED[1].color), "0.7,0.7,0.7,1", "BOX-033 the title is gray")
        near(RENDERED[1].size, textSize, "BOX-033 15 px text")
        eq(rgba(RENDERED[2].color), "1,1,1,1", "BOX-033 searches are white")
        near(RENDERED[2].x, 0.4 + 10 / 1920, "BOX-033 10 px in from the left")
        -- the mouse over the second search: highlighted, yellow
        local row = box.recentRows[2]
        Gui.mouseEvent(g_gui, row.x + 0.01, row.y + row.height * 0.5, false, false, 0)
        eq(box.hoveredRecent, 2, "BOX-033 the row under the mouse")
        RENDERED, RECTS = {}, {}
        Gui.draw(g_gui)
        eq(rgba(RECTS[2].color), "1,1,1,0.12", "BOX-033 the hovered row is highlighted")
        eq(rgba(RENDERED[3].color), "1,0.85,0.1,1", "BOX-033 and its text yellow")
        eq(rgba(RENDERED[2].color), "1,1,1,1", "BOX-033 the other row stays white")
        -- a hidden box lists nothing
        box.root:setVisible(false)
        RECTS = {}
        Gui.draw(g_gui)
        eq(#RECTS, 0, "BOX-033 nothing while the box is hidden")
    ''')


@test
def test_recent_searches_file():
    """The recent searches file: one entry per search with its box, read back at most 5 per box."""
    env = Env()
    env.run('''
        Searchables.addRecentSearch("shop", "fendt")
        Searchables.addRecentSearch("map", "wool")
    ''')
    path = env.profile + "modSettings/FS25_Searchables.xml"
    root = ET.parse(path).getroot()
    check(root.tag, "searchables", "BOX-032 the file's root")
    check(sorted((e.get("box"), e.get("text")) for e in root.iter("recent")), [("map", "wool"), ("shop", "fendt")],
          "BOX-032 one entry per search with its box and text")
    # a file with more than 5 searches of one box (written by hand or an older version): 5 are read
    root = ET.Element("searchables")
    for i in range(7):
        ET.SubElement(root, "recent", box="shop", text="search %d" % i)
    ET.SubElement(root, "recent", box="shop")                       # no text: skipped
    ET.ElementTree(root).write(path, encoding="utf-8")
    env.run('''
        Searchables.loadRecentSearches()
        eq(table.concat(Searchables.getRecentSearches("shop"), "|"), "search 0|search 1|search 2|search 3|search 4",
            "BOX-032 at most 5 per box, in the file's order")
        Searchables.recentSearches = {shop = {"old"}}
        os.remove(Searchables.getRecentFilename())
        Searchables.loadRecentSearches()
        eq(#Searchables.getRecentSearches("shop"), 0, "BOX-032 without a file nothing is remembered")
    ''')
    check(env.lua.eval("Searchables.getRecentFilename()").endswith("modSettings/FS25_Searchables.xml"), True,
          "MOD-006 BOX-032 the file keeps the old zip's name")

@test
def test_construction_box_details():
    """Placeholder and recent key, the game's update, the box without an item menu and with no room at all."""
    env = Env(STORE)
    env.run('''
        local screen = ConstructionScreen.new({name = "construction", items = {{{{storeItem = ITEM.silo}}}}, menuEvents = {}})
        g_gui.screens[ConstructionScreen] = El.new()
        ConstructionScreen.rebuildData(screen)
        ConstructionScreen.update(screen, 16)
        local box = SearchablesConstruction.box
        eq(calls("ConstructionScreen.update"), 1, "BUILD-001 the game's update still runs")
        eq(box.placeholder:getText(), "Search buildings...", "BUILD-001 placeholder")
        eq(box.recentKey, "construction", "BUILD-001 recent searches key")
        eq(box.root.visible, true, "BUILD-010 visible without an item menu")
        local width, height = box:getSize()
        near(box.root.absPosition[1], 40 / 1920, "BUILD-011 without an item menu: 40 px from the left")
        near(box.root.absPosition[2], 1 - height - 40 / 1080, "BUILD-011 and 40 px from the top")
        -- an item menu filling the screen's height: above it would be off screen, so at the top edge
        screen.menuBox = El.new({absPosition = {0.02, 0}, absSize = {0.2, 0.99}})
        ConstructionScreen.update(screen, 16)
        near(box.root.absPosition[2], 1 - height - 8 / 1080, "BUILD-011 stays on screen")
        -- typing with a store item list counts every tab
        box.input:setText("silo"); ConstructionScreen.update(screen, 16)
        eq(box.countText:getText(), "1 found", "BUILD-003 the count when everything matches")
    ''')


@test
def test_controls_box_details():
    """Placeholder, recent key, the in-game menu as the box's menu, the place without a title, rows read once, closing."""
    env = Env()
    env.run('''
        local function cell() return El.new({elements = {El.new({text = ""}), El.new({text = ""})}}) end
        local list = El.new({elements = {cell()}, absPosition = {0.2, 0.1}, absSize = {0.6, 0.6}})
        local frame = InGameMenuSettingsFrame.new({name = "settings", controlsList = list, elements = {El.new()},
            sections = {{title = "Vehicle", rows = {{"Cruise control", "KEY 3"}, {"Lights", "KEY F"}}}}})
        list.dataSource = frame
        g_inGameMenu = InGameMenu.new({name = "ingame"})
        -- count how often the game fills a cell
        local populate = InGameMenuSettingsFrame.populateCellForItemInSection
        local filled = 0
        InGameMenuSettingsFrame.populateCellForItemInSection = function(...) filled = filled + 1; return populate(...) end

        InGameMenuSettingsFrame.update(frame, 16)
        local box = SearchablesControls.box
        eq(calls("InGameMenuSettingsFrame.update"), 1, "CTRL-001 the game's update still runs")
        eq(box.placeholder:getText(), "Search controls...", "CTRL-001 placeholder")
        eq(box.recentKey, "controls", "CTRL-001 recent searches key")
        eq(box.menu, g_inGameMenu, "CTRL-001 the in-game menu holds its buttons while typing")
        local width, height = box:getSize()
        near(box.root.absPosition[1], 0.2 + 0.6 - width, "CTRL-002 right end of the list")
        near(box.root.absPosition[2], 0.1 + 0.6 + 8 / 1080, "CTRL-002 without a title: 8 px above the list")
        list.absSize = {0.6, 0.95}
        InGameMenuSettingsFrame.update(frame, 16)
        near(box.root.absPosition[2], 1 - height - 8 / 1080, "CTRL-002 but on screen")
        list:setVisible(false)
        InGameMenuSettingsFrame.update(frame, 16)
        eq(box.root.visible, false, "CTRL-002 hidden with the controls list")
        list:setVisible(true)

        -- each row is read once until the list is rebuilt (the probe cell is filled once per search)
        box.input:setText("lights"); InGameMenuSettingsFrame.update(frame, 16)
        local afterFirst = filled
        eq(afterFirst, 3, "CTRL-010 the probe and each of the 2 rows read once")
        box.input:setText("cruise"); InGameMenuSettingsFrame.update(frame, 16)
        eq(filled, afterFirst + 1, "CTRL-010 the rows are not read again for the next search")
        eq(box.countText:getText(), "1 of 2", "CTRL-013 count")
        -- closing clears the filter, the count and what the rows said
        box.root.onCloseCallback()
        eq(next(SearchablesControls.rowTexts), nil, "CTRL-015 the row texts are forgotten")
        eq(box.countText:getText(), "", "CTRL-015 no count")
        eq(frame:getNumberOfItemsInSection(list, 1), 2, "CTRL-015 the full list again")
        -- without the in-game menu the box's menu is the page itself
        SearchablesControls.delete()
        g_inGameMenu = nil
        InGameMenuSettingsFrame.update(frame, 16)
        eq(SearchablesControls.box.menu, frame, "CTRL-001 without the in-game menu: the page")
        -- another page's list rebuild does not touch this one
        SearchablesControls.rowTexts = {["1:1"] = "kept"}
        InGameMenuSettingsFrame.setupControlsView(InGameMenuSettingsFrame.new({name = "other"}))
        eq(SearchablesControls.rowTexts["1:1"], "kept", "CTRL-014 only its own page's rebuild")
    ''')


# a map element for the map tests: frame, map element, the ingame map whose layout maps world x/z to 0..1
MAP_SETUP = r'''
gameClass("MapFrame")
mapFrame = MapFrame.new({name = "mapFrame", elements = {El.new()}})
ingameMap = {worldCenterOffsetX = 1024, worldCenterOffsetZ = 1024, worldSizeX = 2048, worldSizeZ = 2048,
    mapExtensionScaleFactor = 1, mapExtensionOffsetX = 0, mapExtensionOffsetZ = 0,
    layout = {getMapObjectPosition = function(self, x, z) return x, 1 - z, 0, x >= 0 and x <= 1 and z >= 0 and z <= 1 end}}
mapElement = IngameMapElement.new({target = mapFrame, absPosition = {0.1, 0.1}, absSize = {0.8, 0.8}, ingameMap = ingameMap})
-- a fake marker of a kind at a world position
function fakeHotspot(kind, x, z, name)
    return {kind = kind, x = x, z = z, name = name or kind, visible = true,
        getIsVisible = function(self) return self.visible end,
        getWorldPosition = function(self) return self.x, self.z end,
        getName = function(self) return self.name end}
end
'''


@test
def test_map_box_details():
    """Placeholder, recent key, a box that can't be made, no owner, the count with no match."""
    env = Env(STORE, WORLD, MAP_SETUP)
    env.run('''
        IngameMapElement.update(mapElement, 16)
        local box = WheresMyStuffMapSearch.boxes[mapFrame]
        eq(box.placeholder:getText(), "Search the map...", "MAP-001 placeholder")
        eq(box.recentKey, "map", "MAP-001 recent searches key")
        -- no match: "nothing found"
        box.input:setText("zzz"); IngameMapElement.update(mapElement, 16)
        g_time = g_time + 300
        IngameMapElement.update(mapElement, 16)
        eq(box.countText:getText(), "nothing found", "MAP-010 BOX-013 no match")
        -- 299 ms is not enough
        box.input:setText("wool"); IngameMapElement.update(mapElement, 16)
        g_time = g_time + 299
        IngameMapElement.update(mapElement, 16)
        eq(#WheresMyStuff.hotspots, 0, "MAP-010 not before 300 ms")
        g_time = g_time + 1
        IngameMapElement.update(mapElement, 16)
        eq(#WheresMyStuff.hotspots, 2, "MAP-010 at 300 ms")
        -- 40% of the screen wide is enough for a box
        local edge = IngameMapElement.new({target = MapFrame.new({elements = {El.new()}}), absPosition = {0, 0}, absSize = {0.4, 0.4}})
        IngameMapElement.update(edge, 16)
        eq(WheresMyStuffMapSearch.boxes[edge.target] ~= nil, true, "MAP-001 a map 40% of the screen wide gets a box")
        -- a map without an owner gets no box
        local orphan = IngameMapElement.new({absPosition = {0, 0}, absSize = {0.8, 0.8}})
        IngameMapElement.update(orphan, 16)
        eq(WheresMyStuffMapSearch.getBox(orphan), nil, "MAP-001 no owner, no box")
        -- an owner whose box can't be made: logged once, not tried every frame
        local broken = IngameMapElement.new({target = MapFrame.new({name = "broken", elements = {}}), absPosition = {0, 0}, absSize = {0.8, 0.8}})
        local before = #LOG
        IngameMapElement.update(broken, 16); IngameMapElement.update(broken, 16)
        eq(WheresMyStuffMapSearch.boxes[broken.target], false, "MAP-001 remembered as failed")
        eq(#LOG, before + 1, "MAP-001 not tried again")
    ''')


@test
def test_map_arrows():
    """Arrows: only the nearest 40, farthest drawn first, in the kind's color, size, tip gap and bob; none when hidden."""
    env = Env(STORE, WORLD, MAP_SETUP)
    env.run('''
        local hotspots = {}
        for i = 1, 45 do hotspots[i] = fakeHotspot(i % 2 == 0 and "bale" or "vehicle", -1024 + i, 0) end
        WheresMyStuff.hotspots = hotspots
        WheresMyStuff.searchQuery = nil
        IngameMapElement.draw(mapElement)
        eq(#OVERLAYS, 0, "MAP-020 no arrows without a search")

        WheresMyStuff.searchQuery = "x"
        WheresMyStuff.searchStartTime = 0
        g_time = 1050   -- shrunk, and the bob at its lowest point for the first arrow
        IngameMapElement.draw(mapElement)
        eq(#OVERLAYS, 40, "MAP-020 only the nearest 40 get an arrow")
        eq(OVERLAYS[1].x > OVERLAYS[40].x, true, "MAP-020 the farthest is drawn first, the nearest last (on top)")
        eq(OVERLAYS[40].filename, WheresMyStuffMapSearch.ARROW_ICON, "MAP-020 the arrow icon")
        eq(WheresMyStuffMapSearch.ARROW_ICON:sub(-14), "icon_arrow.dds", "MAP-020 icon_arrow.dds")
        eq(rgba(OVERLAYS[40].color), rgba(WheresMyStuffHotspot.COLORS.vehicle), "MAP-020 MARK-010 the vehicle's color")
        eq(rgba(OVERLAYS[39].color), rgba(WheresMyStuffHotspot.COLORS.bale), "MAP-020 MARK-010 the bale's color")
        -- the first arrow at 1050 ms: 40 px, centered on the marker, its tip 8 px above it (bob at 0)
        local first = OVERLAYS[40]
        local mapX, mapY = WheresMyStuffMapSearch.worldToScreen(ingameMap, hotspots[1].x, hotspots[1].z)
        near(first.w, 40 / 1920, "MAP-021 shrunk to 40 px")
        near(first.x, mapX - 20 / 1920, "MAP-022 centered on the marker")
        near(first.y, mapY + 8 / 1080, "MAP-022 the tip 8 px above the marker")
        -- a quarter period later the bob is at its top: 4 px higher
        OVERLAYS = {}
        g_time = 1350
        IngameMapElement.draw(mapElement)
        near(OVERLAYS[40].y, mapY + 8 / 1080 + 4 / 1080, "MAP-022 bobs up by 4 px")
        -- the second arrow's wave is 150 ms ahead: an eighth of the period past its top, sin(135 degrees) of 4 px
        local _, mapY2 = WheresMyStuffMapSearch.worldToScreen(ingameMap, hotspots[2].x, hotspots[2].z)
        near(OVERLAYS[39].y, mapY2 + 8 / 1080 + 4 * math.sin(0.75 * math.pi) / 1080, "MAP-022 the next arrow 150 ms ahead")
        -- back down 0.3 s later, and up again after 0.6 s: it bobs up twice per 1.2 s period, never down
        OVERLAYS = {}; g_time = 1650; IngameMapElement.draw(mapElement)
        near(OVERLAYS[40].y, mapY + 8 / 1080, "MAP-022 back down after 0.3 s")
        OVERLAYS = {}; g_time = 1950; IngameMapElement.draw(mapElement)
        near(OVERLAYS[40].y, mapY + 8 / 1080 + 4 / 1080, "MAP-022 up again 0.6 s after the last top")
        -- the bob grows with the shrinking: none at the start
        OVERLAYS = {}; WheresMyStuff.searchStartTime = 5000; g_time = 5000; IngameMapElement.draw(mapElement)
        near(OVERLAYS[40].w, 160 / 1920, "MAP-021 starts at 160 px")
        near(OVERLAYS[40].y, mapY + 8 / 1080, "MAP-022 no bob before the shrinking starts")
        WheresMyStuff.searchStartTime = 0; g_time = 1350
        -- a hidden marker and a marker off the map get no arrow
        OVERLAYS = {}
        hotspots[1].visible = false
        hotspots[2].x = 5000
        IngameMapElement.draw(mapElement)
        eq(#OVERLAYS, 38, "MAP-020 none for hidden markers and markers off the map")
        -- no map: nothing drawn, the game's draw still runs
        OVERLAYS = {}
        IngameMapElement.draw(IngameMapElement.new({target = mapFrame}))
        eq(#OVERLAYS, 0, "MAP-020 no map, no arrows")
        eq(calls("IngameMapElement.draw"), 8, "MAP-020 the game's draw ran every time")

        -- the size over time: cubic ease-out from 160 to 40 px in 900 ms, later arrows start later (at most 400 ms)
        near(WheresMyStuffMapSearch.getArrowSize(1, 450), 160 - 120 * 0.875, "MAP-021 halfway in time: 87.5% of the way")
        near(WheresMyStuffMapSearch.getArrowSize(2, 40), 160, "MAP-021 the second starts 40 ms later")
        near(WheresMyStuffMapSearch.getArrowSize(12, 400), 160, "MAP-021 the 12th starts 400 ms later")
        near(WheresMyStuffMapSearch.getArrowSize(40, 1300), 40, "MAP-021 at most 400 ms later")
        near(WheresMyStuffMapSearch.getArrowSize(1, 5000), 40, "MAP-021 and stays at 40 px")
    ''')


@test
def test_map_results_list_details():
    """The results list: 8 rows, '+n more', km distances, no distance without a camera, colors, the hovered row."""
    env = Env(STORE, WORLD, MAP_SETUP)
    env.run('''
        IngameMapElement.update(mapElement, 16)
        local box = WheresMyStuffMapSearch.boxes[mapFrame]
        local hotspots = {}
        for i = 1, 10 do hotspots[i] = fakeHotspot(i == 1 and "farmland" or "field", i * 500, 0, "spot " .. i) end
        WheresMyStuff.hotspots = hotspots
        WheresMyStuff.searchQuery = "spot"
        IngameMapElement.draw(mapElement)
        eq(#box.listRows, 8, "MAP-030 the nearest 8 are listed")
        eq(DRAWN[1], "500 m", "MAP-030 meters under 1000 m")
        eq(DRAWN[2], "1. spot 1", "MAP-030 number and name")
        eq(DRAWN[4], "2. spot 2", "MAP-030 the second row")
        eq(DRAWN[3], "1.0 km", "MAP-030 from 1000 m in km")
        eq(DRAWN[17], "+2 more", "MAP-030 '+n more' when there are more")
        local rowH = 24 / 1080
        eq(rgba(RECTS[1].color), "0,0,0,0.75", "MAP-030 black background at 75%")
        near(RECTS[1].h, 9 * rowH, "MAP-030 a 24 px row each, and one for '+n more'")
        near(RECTS[1].y + RECTS[1].h, box.root.absPosition[2] - 6 / 1080, "MAP-030 6 px under the box")
        eq(rgba(RECTS[2].color), "0.75,1,0.3,1", "MAP-030 MARK-010 the bar in the kind's color")
        eq(rgba(RENDERED[1].color), "0.7,0.7,0.7,1", "MAP-030 distances gray")
        eq(RENDERED[1].align, RenderText.ALIGN_RIGHT, "MAP-030 distances at the right")
        eq(rgba(RENDERED[2].color), "1,1,1,1", "MAP-030 names white")
        near(RENDERED[2].size, 15 / 1080, "MAP-030 15 px text")
        eq(rgba(RENDERED[17].color), "0.7,0.7,0.7,1", "MAP-030 '+n more' gray")
        -- the mouse over the second row: highlighted, yellow
        local row = box.listRows[2]
        IngameMapElement.mouseEvent(mapElement, row.x + 0.01, row.y + row.height * 0.5, false, false, 0, false)
        DRAWN, RENDERED, RECTS = {}, {}, {}
        IngameMapElement.draw(mapElement)
        eq(rgba(RECTS[3].color), "1,1,1,0.12", "MAP-030 the hovered row is highlighted")
        eq(rgba(RENDERED[4].color), "1,0.85,0.1,1", "MAP-030 and its name yellow")
        eq(rgba(RENDERED[2].color), "1,1,1,1", "MAP-030 the others stay white")
        -- a click on another row, then this one: no navigation target; the same row too late: none either
        local first, second = box.listRows[1], box.listRows[2]
        IngameMapElement.mouseEvent(mapElement, first.x + 0.01, first.y + 0.001, false, true, Input.MOUSE_BUTTON_LEFT, false)
        IngameMapElement.mouseEvent(mapElement, second.x + 0.01, second.y + 0.001, false, true, Input.MOUSE_BUTTON_LEFT, false)
        eq(MAP_TARGET, nil, "MAP-031 two different rows are no double click")
        g_time = g_time + 400
        IngameMapElement.mouseEvent(mapElement, second.x + 0.01, second.y + 0.001, false, true, Input.MOUSE_BUTTON_LEFT, false)
        eq(MAP_TARGET, nil, "MAP-031 400 ms later is too late")
        g_time = g_time + 399
        IngameMapElement.mouseEvent(mapElement, second.x + 0.01, second.y + 0.001, false, true, Input.MOUSE_BUTTON_LEFT, false)
        eq(MAP_TARGET, hotspots[2], "MAP-031 within 400 ms: the navigation target")
        -- a click already used by another element is not taken by the list
        eq(IngameMapElement.mouseEvent(mapElement, second.x + 0.01, second.y + 0.001, false, true, Input.MOUSE_BUTTON_LEFT, true),
            "game", "MAP-031 a used click goes on to the map")
        -- without a camera: no distances
        g_cameraManager = nil
        DRAWN = {}
        IngameMapElement.draw(mapElement)
        eq(DRAWN[1], "", "MAP-030 no distance without a camera")
        -- nothing listed while the box is hidden
        box.root:setVisible(false)
        IngameMapElement.draw(mapElement)
        eq(#box.listRows, 0, "MAP-030 nothing while the box is hidden")
    ''')


@test
def test_map_search_action_details():
    """The Search action on the map waits for dialogs; quick find only without a menu open and with a map page."""
    env = Env(STORE, WORLD, MAP_SETUP)
    env.run('''
        IngameMapElement.update(mapElement, 16)
        local box = WheresMyStuffMapSearch.boxes[mapFrame]
        IngameMapElement.registerActionEvents(mapElement)
        eq(EVENTS[#EVENTS].target, mapElement, "MAP-040 registered for the map, so it goes with the map's actions")
        eq(EVENTS[#EVENTS].textVisible, false, "MAP-040 without a button text")
        g_gui.getIsDialogVisible = function() return true end
        fireSearchAction()
        eq(box:getIsCapturing(), false, "MAP-040 not while a dialog is shown")
        g_gui.getIsDialogVisible = function() return false end
        fireSearchAction()
        eq(box:getIsCapturing(), true, "MAP-040 the cursor in the box")
        box:releaseInput()

        -- quick find while a menu is open, or without a map page: nothing
        PlayerInputComponent.registerGlobalPlayerActionEvents({}, nil)
        g_inGameMenu = InGameMenu.new({pageMapOverview = mapFrame})
        GUI_VISIBLE = true
        fireSearchAction()
        eq(calls("changeScreen"), 0, "MAP-041 not while a menu is open")
        GUI_VISIBLE = false
        g_inGameMenu = InGameMenu.new({})
        fireSearchAction()
        eq(calls("changeScreen"), 0, "MAP-041 not without the map page")
        g_inGameMenu = nil
        fireSearchAction()
        eq(calls("changeScreen"), 0, "MAP-041 not without the in-game menu")
    ''')

@test
def test_find_kind_words_and_filters():
    """Every kind's words and title; filters on contracts, buildings and storage; excludes."""
    env = Env(STORE, WORLD)
    env.run('''
        -- every kind is found by its words and by its name in the player's language
        for kind, words in pairs(WheresMyStuff.KIND_SEARCH_WORDS) do
            local result = WheresMyStuff.newResult(kind, "X", "", nil, 0, 0, "")
            for word in words:gmatch("%S+") do
                eq(WheresMyStuff.matchesSearch(result, {word}), true, "FIND-003 kind " .. kind .. " by " .. word)
            end
            eq(WheresMyStuff.matchesSearch(result, {Searchables.toLower(TEXTS["searchables_kind_" .. kind])}), true,
                "FIND-003 kind " .. kind .. " by its title")
        end
        eq(table.concat({WheresMyStuff.KIND_SEARCH_WORDS.bigBag, WheresMyStuff.KIND_SEARCH_WORDS.farmland,
            WheresMyStuff.KIND_SEARCH_WORDS.sellPoint, WheresMyStuff.KIND_SEARCH_WORDS.contract, WheresMyStuff.KIND_SEARCH_WORDS.storage}, "|"),
            "big bag bigbag|property farmland land plot|sell selling point|contract mission|stored storage silo", "FIND-003 the kinds' words")
        eq(found("bigbag"), "Lime (Big bag) - 1,000 L", "FIND-003 a big bag by 'bigbag'")
        TEXTS.searchables_kind_bale = "Ballen"
        eq(found("ballen"), "Straw (Ballen) - 4,000 L", "FIND-003 the kind's name in the player's language, also on the marker")
        -- filters: contracts by field size and reward, buildings by their shop item, results without the value
        eq(found("contract ha>5"), "Harvesting: Field 12 ($5000, available)", "FIND-005 a contract's field size")
        eq(found("contract $<4000"), "Fertilizing: Field 178 ($3000, active)", "FIND-005 a contract's reward")
        eq(found("silo $<50k"), "Grain Silo", "FIND-005 a building's shop price")
        eq(found("silo $<40k"), "", "FIND-005 a building's shop price that does not fit")
        eq(found("barn $<1m"), "", "FIND-005 a building without a shop item has no price")
        eq(found("wool l>=500 l<=500"), "Wool (Pallet) - 500 L", "FIND-005 a pallet's fill level")
        eq(found("round bale l>3000"), "Straw (Ballen) - 4,000 L", "FIND-005 a bale's fill level")
        eq(found("vehicle dirt<50"), "Fendt 724 Vario (fuel 10%, damage 50%) | John Deere X9 (helper working, leased)", "FIND-005 dirt in percent")
        eq(found("lime ha>1"), "Field 5 (Wheat, ready to harvest, needs lime)", "FIND-005 a field's size, not a big bag's")
        -- a filter alone searches too
        eq(found("ha>6"), "Field 12 (Wheat, growing, needs fertilizer)", "FIND-001 FIND-005 FIND-006 a filter without words")
    ''')


@test
def test_find_vehicle_details():
    """Fuel, damage and dirt thresholds, electric vehicles, parked versus driven, words in the player's language."""
    env = Env(STORE, WORLD)
    env.run('''
        local tractor = VEHICLE.tractor
        tractor.fill = {FillType.DIESEL, 80, 400}          -- 20%: not low
        tractor.damage = 0.3                               -- 30%: damaged
        tractor.dirt = 0.5                                 -- 50%: dirty
        eq(found("fendt"), "Fendt 724 Vario (damage 30%, dirty)", "FIND-011 FIND-013 20% fuel is not low; 30% damage and 50% dirt are shown")
        eq(found("wash"), "Fendt 724 Vario (damage 30%, dirty)", "FIND-011 dirty by 'wash'")
        eq(found("repair"), "Fendt 724 Vario (damage 30%, dirty)", "FIND-011 damaged by 'repair'")
        eq(found("fuel"), "", "FIND-011 'fuel' finds only vehicles low on fuel")
        tractor.damage, tractor.dirt = 0.29, 0.49
        eq(found("fendt"), "Fendt 724 Vario", "FIND-011 FIND-013 under the thresholds: no label")
        eq(found("damaged"), "", "FIND-011 29% is not damaged")
        tractor.fill = {FillType.DIESEL, 79, 400}
        eq(found("vehicle low"), "Fendt 724 Vario (fuel 20%)", "FIND-011 under 20% fuel by 'low', rounded on the label")
        -- an electric vehicle: its charge counts as fuel
        local ev = VEHICLE.harvester
        ev.getConsumerFillUnitIndex = function(self, fillTypeIndex) return fillTypeIndex == FillType.ELECTRICCHARGE and 2 or nil end
        ev.fill = {FillType.ELECTRICCHARGE, 50, 1000}
        eq(found("deere"), "John Deere X9 (fuel 5%, helper working, leased)", "FIND-011 electric charge counts as fuel")
        -- helper words and parked versus driven
        eq(found("ai worker"), "John Deere X9 (fuel 5%, helper working, leased)", "FIND-012 a helper by 'ai' and 'worker'")
        eq(found("lease"), "John Deere X9 (fuel 5%, helper working, leased)", "FIND-012 leased by 'lease'")
        eq(found("idle"), "Fendt 724 Vario (fuel 20%)", "FIND-012 parked by 'idle'")
        tractor.getIsControlled = function() return true end
        eq(found("parked"), "", "FIND-012 a vehicle someone drives is not parked")
        tractor.getIsControlled = nil
        -- the words in the player's language
        TEXTS.searchables_vehicle_parked = "abgestellt"
        TEXTS.searchables_vehicle_fuel = "Kraftstoff"
        eq(found("abgestellt"), "Fendt 724 Vario (Kraftstoff 20%)", "FIND-012 FIND-011 the player's language, also on the label")
        eq(found("kraftstoff"), "Fendt 724 Vario (Kraftstoff 20%) | John Deere X9 (Kraftstoff 5%, helper working, leased)", "FIND-011 low fuel in the player's language")
    ''')


@test
def test_find_stock_and_building_details():
    """Bales that need no saving, square bales, bar limits of pens, production limits."""
    env = Env(STORE, WORLD)
    env.run('''
        BALE.round.getNeedsSaving = function() return false end
        eq(found("bale"), "", "FIND-020 a bale that does not need saving is left out")
        BALE.round.getNeedsSaving = nil
        BALE.round.isRoundbale = false
        eq(found("square bale"), "Straw (Bale) - 4,000 L", "FIND-021 a square bale")
        eq(found("straw"), "Straw (Bale) - 4,000 L", "FIND-021 by the fill type's name")
        eq(found("sapling"), "", "FIND-020 tree sapling pallets are pallets, named by their content")
        eq(found("empty pallet"), "Empty (Pallet)", "FIND-020 FIND-021 the empty tree sapling pallet")
        -- pens: exactly 20% is not low, exactly 80% of a bar where full is bad is not low either
        PLACEABLE.barn.getConditionInfos = function() return {{title = "Water", ratio = 0.2}, {title = "Cleanliness", ratio = 0.8, invertedBar = true}} end
        PLACEABLE.barn.getFoodInfos = function() return {{title = "Hay", ratio = 0.19}} end
        eq(found("barn"), "Cow Barn (12 animals; low: Hay)", "FIND-031 under 20% is low, 20% is not, 80% of an inverted bar is not")
        TEXTS.searchables_low = "niedrig"
        eq(found("niedrig hay"), "Cow Barn (12 animals; niedrig: Hay)", "FIND-031 'low' in the player's language")
        -- production: exactly one run's input is not missing; 95% of the capacity is full, less is not
        local storage = PLACEABLE.bakery.spec_productionPoint.productionPoint.storage
        storage.getFillLevel = function(self, i) return i == FillType.FLOUR and 10 or 950 end
        eq(found("bakery"), "Bakery (makes Bread; full Bread)", "FIND-032 enough input for one run, output at 95%")
        storage.getFillLevel = function(self, i) return i == FillType.FLOUR and 10 or 949 end
        eq(found("bakery"), "Bakery (makes Bread)", "FIND-032 under 95% is not full")
        eq(found("production"), "Bakery (makes Bread)", "FIND-032 found by 'production'")
        eq(found("full"), "", "FIND-032 nothing full")
        storage.getCapacity = function() return 0 end
        storage.getFillLevel = function() return 5000 end
        eq(found("bakery"), "Bakery (makes Bread)", "FIND-032 no capacity: never full")
    ''')


@test
def test_find_storage_and_selling_details():
    """'storage' and the translated stored word; a price of 0, goods off the price list, 'for sale' with the sell word."""
    env = Env(STORE, WORLD)
    env.run('''
        eq(found("storage wheat"), "Grain Silo: Wheat 25,000 l", "FIND-040 'storage' works like 'stored'")
        TEXTS.searchables_stored = "gelagert"
        eq(found("gelagert wheat"), "Grain Silo: Wheat 25,000 l", "FIND-040 the word in the player's language")
        eq(found("wheat"), "Field 5 (Wheat, ready to harvest, needs lime) | Field 12 (Wheat, growing, needs fertilizer)",
            "FIND-040 FIND-002 without the word storage is not searched")
        -- a storage without a building is named "Storage"
        local storages = g_currentMission.storageSystem.getStorages
        g_currentMission.storageSystem.getStorages = function()
            return {{getOwnerFarmId = function() return 1 end, getFillLevels = function() return {[FillType.WOOL] = 2000} end,
                rootNode = VEHICLE.woolBig.rootNode}}
        end
        eq(found("stored wool"), "Storage: Wool 2,000 l", "FIND-040 a storage without a building")
        g_currentMission.storageSystem.getStorages = storages

        -- selling: a price of 0 is no offer; goods off the price list never count
        local stations = g_currentMission.storageSystem.getUnloadingStations
        g_currentMission.storageSystem.getUnloadingStations = function()
            local list = stations()
            local free = {isSellingPoint = true, rootNode = VEHICLE.woolBig.rootNode, acceptedFillTypes = {[FillType.WHEAT] = true, [FillType.DIESEL] = true},
                getEffectiveFillTypePrice = function(self, i) return i == FillType.DIESEL and 2 or 0 end, getName = function() return "Free Dump" end}
            table.insert(list, free)
            return list
        end
        eq(found("sell wheat"), "Grain Elevator: Wheat $250 / 1000 l | Mill: Wheat $500 / 1000 l (best price)",
            "FIND-050 a price of 0 is no offer; hidden and non-selling stations are left out")
        eq(found("sell diesel"), "", "FIND-052 goods the price list does not show")
        local offers = {}
        for _, result in ipairs(WheresMyStuff.search("sell", 1)) do table.insert(offers, result.name) end
        table.sort(offers)
        eq(table.concat(offers, " | "), "Grain Elevator: Wheat $250 / 1000 l | Grain Elevator: Wool $1500 / 1000 l (best price)"
            .. " | Mill: Wheat $500 / 1000 l (best price)", "FIND-050 FIND-051 'sell' alone: everything, best price per goods")
        TEXTS.searchables_sell = "verkaufen"
        eq(found("verkaufen wool"), "Grain Elevator: Wool $1500 / 1000 l (best price)", "FIND-050 the word in the player's language")
        -- "for sale" contains the sell word in some languages: never a selling search
        TEXTS.searchables_forSale = "zu verkaufen"
        eq(found("zu verkaufen $<100k"), "Property 12 (zu verkaufen, $80000, 6.4 ha)", "FIND-052 FIND-070 the translated 'for sale'")
        eq(found("sell wheat for sale"), "", "FIND-052 'for sale' turns off the selling search")
        -- left-out words and filters work in a selling search, left-out words in a storage search
        eq(found("sell wheat -mill"), "Grain Elevator: Wheat $250 / 1000 l", "FIND-050 left-out words leave out offers")
        eq(found("sell wheat -mill -elevator"), "", "FIND-050 every left-out word counts")
        eq(found("sell wheat $<300"), "Grain Elevator: Wheat $250 / 1000 l", "FIND-050 a price filter compares the price per 1000 l")
        eq(found("sell wheat $>400"), "Mill: Wheat $500 / 1000 l (best price)", "FIND-050 FIND-051 a price filter the other way")
        eq(found("sell $>1000"), "Grain Elevator: Wool $1500 / 1000 l (best price)", "FIND-050 a price filter on everything sold")
        eq(found("sell wheat hp>200"), "", "FIND-050 a filter a selling point has no value for finds no offer")
        eq(found("sell wheat -mill $<1000"), "Grain Elevator: Wheat $250 / 1000 l", "FIND-050 left-out words and filters together")
        eq(found("stored wheat -grain"), "", "FIND-040 left-out words leave out storages")
        eq(found("stored wheat -oats"), "Grain Silo: Wheat 25,000 l", "FIND-040 a left-out word the entry doesn't have keeps it")
    ''')


@test
def test_find_field_details():
    """Field names, every state and work, the game's settings, field-state words, properties, contracts."""
    env = Env(STORE, WORLD)
    env.run('''
        local function search(text) g_time = g_time + WheresMyStuff.FIELD_STATUS_MAX_AGE; return found(text) end
        -- the farm's own field has its own category
        local results = WheresMyStuff.scanFields(1)
        eq(results[1].category, "Owned field", "FIND-060 the farm's own field")
        eq(results[2].category, "Field", "FIND-060 another field")
        eq(search("mine"), "Field 5 (Wheat, ready to harvest, needs lime)", "FIND-060 by 'mine'")
        FIELD[12].name = "North Field"
        eq(search("north"), "North Field (Wheat, growing, needs fertilizer)", "FIND-060 a field's own name")
        FIELD[12].name = "12"
        -- harvested, plowing, weeds, stones, rolling
        FIELD_STATES["-100:0"] = {isValid = true, fruitTypeIndex = 1, growthState = 7, limeLevel = 1, sprayLevel = 1, plowLevel = 0,
            weedState = 2, stoneLevel = 1, rollerLevel = 1}
        local label = "Field 5 (Wheat, harvested, needs plowing, weeds, stones, needs rolling)"
        eq(search("harvested"), label, "FIND-061 harvested (a cut state)")
        eq(search("stubble"), label, "FIND-061 FIND-063 by 'stubble'")
        eq(search("plow"), label, "FIND-061 by 'plow'")
        eq(search("plough"), label, "FIND-061 by the other spelling players type")
        eq(search("roller"), label, "FIND-061 by 'roller'")
        eq(search("weeds stones"), label, "FIND-061 weeds and stones")
        -- the game's settings switch work off
        local info = g_currentMission.missionInfo
        info.plowingRequiredEnabled, info.weedsEnabled, info.stonesEnabled = false, false, false
        eq(search("5"), "Field 5 (Wheat, harvested, needs rolling)", "FIND-062 plowing, weeds and stones switched off")
        -- growth 0 is no state; no crop: only the work
        FIELD_STATES["-100:0"] = {isValid = true, fruitTypeIndex = 1, growthState = 0, limeLevel = 1, sprayLevel = 0, plowLevel = 1}
        eq(search("5"), "Field 5 (Wheat, needs fertilizer)", "FIND-061 growth 0 is no state")
        FIELD_STATES["-100:0"] = {isValid = true, fruitTypeIndex = FruitType.UNKNOWN, limeLevel = 0, sprayLevel = 1, plowLevel = 1}
        eq(search("5"), "Field 5 (needs lime)", "FIND-061 no crop")
        FIELD_STATES["-100:0"] = {isValid = true, fruitTypeIndex = 1, growthState = 6, limeLevel = 1, sprayLevel = 1, plowLevel = 1}
        eq(search("ready"), "Field 5 (Wheat, ready to harvest)", "FIND-061 the last harvest state is ready too")
        FIELD_STATES["-100:0"].growthState = 4
        eq(search("growing"), "Field 5 (Wheat, growing) | Field 12 (Wheat, growing, needs fertilizer)", "FIND-061 before the first harvest state: growing")
        -- labels and field-state words in the player's language
        TEXTS.searchables_state_growing = "wachsend"
        TEXTS.searchables_state_harvest = "erntereif jetzt"
        eq(search("wachsend"), "Field 5 (Wheat, wachsend) | Field 12 (Wheat, wachsend, needs fertilizer)", "FIND-061 FIND-063 the translated label")
        eq(WheresMyStuff.hasFieldStateWord({"wachsend"}), true, "FIND-063 a one-word translation is a field-state word")
        eq(WheresMyStuff.hasFieldStateWord({"jetzt"}), false, "FIND-063 a translation of several words is not")
        eq(WheresMyStuff.hasFieldStateWord({"wheat"}), false, "FIND-063 a crop is not a field-state word")
        -- properties: a named one, "buy", and no NPC name once a farm owns it
        FARMLAND[44].name = "Lakeside"
        eq(search("lakeside"), "Lakeside (for sale, $250000, 2.2 ha)", "FIND-070 a property's own name")
        eq(search("buy $>200k"), "Lakeside (for sale, $250000, 2.2 ha)", "FIND-070 for sale by 'buy'")
        FARMLAND[1780].npcIndex = 3
        eq(search("huber"), "Field 12 (Wheat, wachsend, needs fertilizer)", "FIND-070 FIND-060 no NPC name on land a farm owns")
        -- contracts: the plural, the translated word, the type, available and active
        eq(search("contracts active"), "Fertilizing: Field 178 ($3000, active)", "FIND-080 'contracts' and 'active'")
        eq(search("contract harvestmission"), "Harvesting: Field 12 ($5000, available)", "FIND-080 by the contract type")
        TEXTS.searchables_contract = "auftrag"
        TEXTS.searchables_contractAvailable = "offen"
        eq(search("auftrag offen"), "Harvesting: Field 12 ($5000, offen)", "FIND-080 the words in the player's language")
    ''')


@test
def test_markers_details():
    """The marker's icon, size, color and name; removing hands each to the game; every kind's color; a hidden field."""
    env = Env(STORE, WORLD)
    env.run('''
        g_currentMission.removeMapHotspot = function(self, hotspot)
            hit("removeMapHotspot")
            if MAP_TARGET == hotspot then MAP_TARGET = nil end     -- what the game does with its map target
        end
        WheresMyStuff.runSearch("wool", 1)
        local hotspot = WheresMyStuff.hotspots[1]
        eq(hotspot.icon.filename, WheresMyStuffHotspot.ICON, "MARK-003 the mod's dot")
        eq(WheresMyStuffHotspot.ICON:sub(-15), "icon_marker.dds", "MARK-003 icon_marker.dds")
        near(hotspot.width, 20 / 1920, "MARK-003 20 px wide"); near(hotspot.height, 20 / 1080, "MARK-003 20 px high")
        eq(rgba(hotspot.icon.color), rgba(WheresMyStuffHotspot.COLORS.pallet), "MARK-003 MARK-010 colored by its kind")
        eq(hotspot.name, "Wool (Pallet) - 500 L", "MARK-003 named like its result")
        g_currentMission:setMapTargetHotspot(hotspot)
        WheresMyStuff.removeHotspots()
        eq(calls("removeMapHotspot"), 2, "MARK-002 every marker is taken off the map")
        eq(calls("MapHotspot.delete"), 2, "MARK-002 and deleted")
        eq(MAP_TARGET, nil, "MARK-002 the map target with it")
        -- a static marker follows the map's own visibility (its filter)
        WheresMyStuff.runSearch("178", 1)
        local field = WheresMyStuff.hotspots[1]
        field.visible = false
        eq(field:getIsVisible(), false, "MARK-004 a field marker hides with the map filter")
        -- every kind's color
        local expected = {pallet = "1,0.6,0.1,1", bigBag = "0.25,0.6,1,1", bale = "0.45,0.85,0.25,1", vehicle = "1,0.25,0.85,1",
            building = "1,0.85,0.1,1", field = "0.3,0.95,0.95,1", farmland = "0.75,1,0.3,1", sellPoint = "1,0.4,0.4,1",
            contract = "0.7,0.45,1,1", storage = "0.85,0.65,0.4,1"}
        for kind, color in pairs(expected) do eq(rgba(WheresMyStuffHotspot.getColor(kind)), color, "MARK-010 color of " .. kind) end
        for kind in pairs(WheresMyStuff.KIND_SEARCH_WORDS) do eq(expected[kind] ~= nil, true, "MARK-010 a color for every kind: " .. kind) end
    ''')

@test
def test_console_searchables_commands():
    """searchablesDumpUi, searchablesDumpItem, searchablesDumpList (also delayed) and searchablesMove on the other boxes."""
    env = Env(STORE)
    env.run('''
        PRINTED = {}
        print = function(...) table.insert(PRINTED, table.concat({...}, " ")) end
        local function printed(text)
            for _, line in ipairs(PRINTED) do if line:find(text, 1, true) then return line end end
        end
        -- the element tree of the open screen
        local deep = El.new({typeName = "Deep"})
        local title = El.new({typeName = "Text", id = "title", profile = "fs25_title", absPosition = {0.5, 0.9}, absSize = {0.1, 0.05}})
        local screen = El.new({typeName = "GuiElement", elements = {title, El.new({typeName = "Bitmap", visible = false}),
            El.new({typeName = "Box", elements = {deep}})}})
        g_gui.currentGui, g_gui.currentGuiName = {target = screen}, "ShopMenu"
        eq(Searchables:consoleDumpUi("1"), "Done.", "CMD-003 answer")
        eq(PRINTED[1], "Element tree of 'ShopMenu' (depth 1):", "CMD-003 the header with the depth")
        local line = printed("id=title")
        eq(line ~= nil and line:find("profile=fs25_title", 1, true) ~= nil, true, "CMD-003 type, id and profile")
        eq(line:find(" 960, 972", 1, true) ~= nil and line:find(" 192,  54", 1, true) ~= nil, true, "CMD-003 position and size in 1920x1080 pixels")
        eq(printed("Bitmap"):sub(-8), "(hidden)", "CMD-003 hidden elements are marked")
        eq(printed("Deep"), nil, "CMD-003 not deeper than asked")
        PRINTED = {}
        Searchables:consoleDumpUi()
        eq(printed("Deep") ~= nil, true, "CMD-003 6 levels by default")

        -- the lists on the open screen
        PRINTED = {}
        local cells = {}
        for i = 1, 6 do cells[i] = El.new({elements = {El.new({text = "row " .. i})}}) end
        table.insert(cells, 1, El.new({elements = {El.new({text = ""})}}))          -- a cell without text is skipped
        local dataSource = {name = "controlsSource", rows = 3,
            getNumberOfSections = function() return 2 end,
            getNumberOfItemsInSection = function(self, list, section) return section * 3 end}
        local list = El.new({id = "controlsList", profile = "fs25_list", dataSource = dataSource, elements = cells})
        local view = El.new({elements = {list, El.new({id = "hiddenList", dataSource = dataSource, visible = false})}})
        local page = ShopMenu.new({name = "settings", elements = {view}})
        g_gui.currentGui, g_gui.currentGuiName = {target = page}, "InGameMenu"
        eq(Searchables:consoleDumpList(), "Done. Send the log (Documents/My Games/FarmingSimulator2025/log.txt).", "CMD-005 answer")
        eq(PRINTED[1], "Lists on 'InGameMenu' (current page: -): 1", "CMD-005 visible lists only")
        eq(printed("List 1:"), "List 1: id=controlsList profile=fs25_list class of data source=controlsSource", "CMD-005 the list")
        eq(printed("sections:"), "  sections: 2", "CMD-005 sections")
        eq(printed("section 2:"), "  section 2: 6 rows", "CMD-005 rows per section")
        eq(printed("rows ") ~= nil, true, "CMD-005 the data source's fields")
        local rows = 0
        for _, text in ipairs(PRINTED) do if text:find("^  row: ") then rows = rows + 1 end end
        eq(rows, 5, "CMD-005 the first 5 rows with text")
        eq(printed("  screen:") ~= nil, true, "CMD-005 the screen's fields")
        g_gui.currentGui = nil
        eq(Searchables:consoleDumpList(), "No screen is open. Open the screen with the list first (the console works on top of it).",
            "CMD-005 without a screen")
        eq(Searchables:consoleDumpUi(), "No screen is open. Open the shop or construction screen first (the console works on top of it).",
            "CMD-003 without a screen")

        -- delayed: printed from the GUI's update once the time is up
        g_time = 1000
        eq(Searchables:consoleDumpList("5"), "Open the screen now. The lists are printed to the log in 5 seconds.", "CMD-006 answer")
        g_gui.currentGui = {target = page}
        PRINTED = {}
        g_time = 5999
        Gui.update(g_gui, 16)
        eq(#PRINTED, 0, "CMD-006 not before the time is up")
        g_time = 6000
        Gui.update(g_gui, 16)
        eq(PRINTED[1], "Lists on 'InGameMenu' (current page: -): 1", "CMD-006 printed when the time is up")
        eq(PRINTED[#PRINTED], "Done. Send the log (Documents/My Games/FarmingSimulator2025/log.txt).", "CMD-006 with the answer")
        PRINTED = {}
        Gui.update(g_gui, 16)
        eq(#PRINTED, 0, "CMD-006 once")
        eq(calls("Gui.update"), 3, "CMD-006 the game's GUI update still runs")

        -- the first entry of a shop list, or what to do without one
        eq(Searchables:consoleDumpItem(), "Open a shop list (a category, brand, sales or owned vehicles) first.", "CMD-004 without a shop list")
        -- the other boxes move too
        eq(Searchables:consoleMove("construction", "5", "7"), "Offset is now 5, 7 px. Put these values in OFFSET_X / OFFSET_Y to keep them.",
            "CMD-002 the construction box")
        eq(Searchables:consoleMove("CONTROLS", "-3", "2"), "Offset is now -3, 2 px. Put these values in OFFSET_X / OFFSET_Y to keep them.",
            "CMD-002 the controls box, any case")
        eq(Searchables:consoleMove("shop", "x", "1"), "Usage: searchablesMove shop|construction|controls <dxPx> <dyPx>   (positive moves right / up)",
            "CMD-002 usage when a number is missing")
    ''')


@test
def test_console_wms_commands():
    """The wms commands' other answers: usages, unknown fill types, ALL, LEFTOVERS, the limit, nothing to show, wmsField."""
    env = Env(STORE, WORLD)
    env.run('''
        PRINTED = {}
        print = function(...) table.insert(PRINTED, table.concat({...}, " ")) end
        -- wmsSummary prints a line per fill type, the empty ones last
        WheresMyStuff:consoleSummary()
        eq(PRINTED[1], "Where's My Stuff? - farm 1", "CMD-012 the header")
        eq(PRINTED[2]:find("Wool", 1, true) ~= nil and PRINTED[2]:find("2,000 L", 1, true) ~= nil and PRINTED[2]:find("2 pallets (WOOL)", 1, true) ~= nil,
            true, "CMD-012 liters, value, counts and name per fill type")
        eq(PRINTED[#PRINTED]:find("Empty pallets / big bags", 1, true) ~= nil, true, "CMD-012 the empty ones")
        eq(WheresMyStuff:consoleSummary("2"), "Total estimated value: $900. Use 'wmsList <fillType>' to see where items are.", "CMD-012 another farm by id")

        eq(WheresMyStuff:consoleList(), "Usage: wmsList <fillType> [farmId]   e.g. wmsList WOOL, or wmsList EMPTY", "CMD-013 usage")
        eq(WheresMyStuff:consoleList("milk"), "Farm 1 has nothing of 'milk'. Run wmsSummary to see fill type names.", "CMD-013 nothing of that kind")
        eq(WheresMyStuff:consoleList("wool", "x"), "Invalid farm id 'x'", "CMD-011 CMD-013 a bad farm id")
        eq(WheresMyStuff:consoleList("EMPTY"), "1 item(s). Use 'wmsShow EMPTY' to mark them on the map.", "CMD-013 the empty ones")
        PRINTED = {}
        eq(WheresMyStuff:consoleList("Straw"), "1 item(s). Use 'wmsShow STRAW' to mark them on the map.", "CMD-013 by title")
        PRINTED = {}
        WheresMyStuff:consoleList("wool")
        eq(PRINTED[1], "Wool - 2 pallets", "CMD-013 the group first")
        eq(PRINTED[2]:find("500 L", 1, true) ~= nil and PRINTED[2]:find("10 m away", 1, true) ~= nil, true, "CMD-013 nearest first, with the distance")
        eq(PRINTED[3]:find("1,500 L", 1, true) ~= nil and PRINTED[3]:find("Off farmland", 1, true) ~= nil, true, "CMD-013 CMD-021 then the next, with its location")

        eq(WheresMyStuff:consoleShow(), "Usage: wmsShow <fillType|ALL|LEFTOVERS|EMPTY> [farmId]   e.g. wmsShow WOOL", "CMD-015 usage")
        eq(WheresMyStuff:consoleShow("ALL"), "Marked 5 items on the map (filter: Other). Pallets orange, big bags blue, bales green. Use 'wmsHide' to clear.",
            "CMD-015 ALL")
        eq(WheresMyStuff:consoleShow("leftovers"), "Marked 1 items on fields on the map (filter: Other). Pallets orange, big bags blue, bales green. Use 'wmsHide' to clear.",
            "CMD-015 LEFTOVERS in any case")
        eq(WheresMyStuff:consoleShow("milk"), "Farm 1 has nothing of 'milk'. Run wmsSummary to see fill type names.", "CMD-015 nothing of that kind")
        eq(WheresMyStuff:consoleShow("wool", "x"), "Invalid farm id 'x'", "CMD-011 CMD-015 a bad farm id")
        WheresMyStuff.MAX_HOTSPOTS = 2
        eq(WheresMyStuff:consoleShow("ALL"), "Marked 2 items on the map (filter: Other). Pallets orange, big bags blue, bales green."
            .. " 3 farthest left out (limit 2). Use 'wmsHide' to clear.", "CMD-015 capped")
        WheresMyStuff.MAX_HOTSPOTS = 500
        -- the bale leaves the field: nothing left
        NODES[BALE.round.nodeId] = {3000, 0, 3000}
        eq(WheresMyStuff:consoleLeftovers(), "Nothing left on your fields.", "CMD-014 nothing on fields")
        eq(WheresMyStuff:consoleShow("LEFTOVERS"), "No items on fields to show.", "CMD-015 nothing to show")
        eq(#WheresMyStuff.hotspots, 0, "CMD-015 and the markers are removed")
        eq(WheresMyStuff:consoleGoto("LEFTOVERS"), "No items on fields to show.", "CMD-017 nothing to go to")
        eq(WheresMyStuff:consoleGoto(), "Usage: wmsGoto <fillType|ALL|LEFTOVERS|EMPTY> [farmId]   e.g. wmsGoto LEFTOVERS", "CMD-017 usage")

        eq(WheresMyStuff:consoleTarget(), "No markers. Use wmsFind or wmsShow first.", "CMD-018 no markers")
        WheresMyStuff:consoleShow("wool")
        eq(WheresMyStuff:consoleTarget(), "Target set: Wool (Pallet) - 500 L at Off farmland.", "CMD-018 the first without a number")
        eq(WheresMyStuff:consoleTarget("abc"), "Pick a number from 1 to 2.", "CMD-018 not a number")
        -- an error is the answer, never "Target set" on a marker of an earlier search
        MAP_TARGET = nil
        eq(WheresMyStuff:consoleGoto("milk"), "Farm 1 has nothing of 'milk'. Run wmsSummary to see fill type names.",
            "CMD-017 wmsGoto of something the farm doesn't have answers wmsShow's error")
        eq(MAP_TARGET, nil, "CMD-017 and sets no target")
        eq(#WheresMyStuff.hotspots, 2, "CMD-017 the markers already on the map stay")
        eq(WheresMyStuff:consoleGoto("wool", "x"), "Invalid farm id 'x'", "CMD-011 CMD-017 wmsGoto with a bad farm id")
        eq(MAP_TARGET, nil, "CMD-017 a bad farm id sets no target")

        eq(WheresMyStuff:consoleFind(), "Usage: wmsFind <text>   e.g. wmsFind fendt, wmsFind wool, wmsFind silo, wmsFind field 12", "CMD-019 usage")
        PRINTED = {}
        WheresMyStuff:consoleFind("wool")
        eq(PRINTED[1]:sub(1, 15), "   1. pallet   ", "CMD-019 numbered, nearest first, with the kind")
        eq(PRINTED[1]:find("10 m away", 1, true) ~= nil, true, "CMD-019 with the distance")

        PRINTED = {}
        eq(WheresMyStuff:consoleField("5"), "  search sees: Wheat, ready to harvest, needs lime", "CMD-020 by number")
        eq(PRINTED[1]:sub(1, 64), "Field 5 at -100, 0: valid=true fruit=WHEAT growth=5 (harvest 5-6", "CMD-020 what the ground says")
        eq(PRINTED[2]:find("lime=0", 1, true) ~= nil, true, "CMD-020 the levels")
        eq(WheresMyStuff:consoleField("12"), "  search sees: Wheat, growing, needs fertilizer", "CMD-020 by name")
        eq(WheresMyStuff:consoleField("178"), "  search sees: (nothing)", "CMD-020 nothing to see")
        eq(WheresMyStuff:consoleField("no position"), "Could not read field no position (no position)", "CMD-020 a field without a position")
    ''')


@test
def test_package_moddesc_and_texts():
    """modDesc.xml: title, author, icon, languages, scripts, the action and its bindings; the l10n files; the zip name."""
    title = MODDESC.find("title")
    check({e.tag: e.text for e in title}, {"en": "Searchables"}, "MOD-001 title")
    check(MODDESC.findtext("author"), "DTM Mods, Fennell", "MOD-001 author")
    check(MODDESC.get("descVersion"), "116", "MOD-001 descVersion")
    check(MODDESC.find("multiplayer").get("supported"), "true", "MOD-001 multiplayer")
    check(MODDESC.findtext("iconFilename"), "icon_searchables.dds", "MOD-001 icon")
    assert os.path.exists(os.path.join(ROOT, "icon_searchables.dds")), "MOD-001 the icon is in the mod"
    languages = ["en", "de", "fr", "fc", "es", "ea", "it", "pt", "br", "nl", "pl", "cz", "hu", "ro", "tr", "ru", "uk", "da", "fi",
                 "no", "sv", "jp", "kr", "cs", "ct", "id", "vi"]
    check([e.tag for e in MODDESC.find("description")], languages, "MOD-001 the description's languages")
    check(all((e.text or "").strip() for e in MODDESC.find("description")), True, "MOD-001 no empty description")
    check(SCRIPTS, ["scripts/Searchables.lua", "scripts/SearchablesSearchBox.lua", "scripts/SearchablesShop.lua",
                    "scripts/SearchablesConstruction.lua", "scripts/SearchablesControls.lua", "scripts/WheresMyStuffHotspot.lua",
                    "scripts/WheresMyStuff.lua", "scripts/WheresMyStuffMapSearch.lua"], "MOD-002 the scripts in load order")
    check(ACTIONS, ["SEARCHABLES_SEARCH"], "MOD-003 one action")
    bindings = {b.get("device"): b.get("input") for a in MODDESC.find("inputBinding") for b in a
                if a.get("action") == "SEARCHABLES_SEARCH"}
    check(bindings, {"KB_MOUSE_DEFAULT": "KEY_lctrl KEY_f", "GAMEPAD_DEFAULT": "BUTTON_10"}, "MOD-003 Left Ctrl + F and the right stick")
    check(TEXTS["input_SEARCHABLES_SEARCH"], "Search", "MOD-003 named Search in the controls")
    check(MODDESC.find("l10n").get("filenamePrefix"), "translations/translation", "MOD-004 the l10n files")

    # every language has the same keys, the help's and the scripts' texts, and the same placeholders
    files = {}
    for lang in languages:
        path = os.path.join(ROOT, "translations", "translation_%s.xml" % lang)
        files[lang] = {e.get("name"): e.get("text") for e in ET.parse(path).getroot().iter("text")}
    check(sorted(os.listdir(os.path.join(ROOT, "translations"))), sorted("translation_%s.xml" % l for l in languages),
          "MOD-004 one file per language, no others")
    help_keys = set(re.findall(r"\$l10n_(\w+)", read("help/helpLine.xml")))
    script_keys = set()
    for script in SCRIPTS:
        script_keys |= set(re.findall(r'getText\("(searchables_\w+)"\)', read(script)))
    for lang, texts in files.items():
        check(sorted(set(texts) ^ set(TEXTS)), [], "MOD-004 the keys of translation_%s.xml" % lang)
        check(sorted(k for k in help_keys | script_keys if not (texts.get(k) or "").strip()), [], "MOD-004 texts in translation_%s.xml" % lang)
        for key in ("searchables_countFound", "searchables_countOf", "searchables_fieldName", "searchables_farmlandName",
                    "searchables_animalCount", "searchables_moreResults"):
            check(re.findall(r"%[ds]", texts[key]), re.findall(r"%[ds]", TEXTS[key]), "MOD-005 placeholders of %s in %s" % (key, lang))
    check(len(re.findall(r"%[ds]", TEXTS["searchables_countOf"])), 2, "MOD-005 two numbers in the count")
    build = read(".github/workflows/build.yml")
    check(re.search(r"^\s*zip-name:\s*(\S+)", build, re.M).group(1), "FS25_DTMSearchables", "MOD-006 the release zip's name")


@test
def test_package_lifecycle_details():
    """The loaded message and the recent searches at loadMap, skipping 50 items per frame, leaving the map, the help."""
    env = Env(STORE, WORLD, SCREENS, MAP_SETUP)
    env.run('''
        -- the recent searches of the last session are read when the map loads
        Searchables.addRecentSearch("map", "wool")
        Searchables.recentSearches = {}
        for _, listener in ipairs(LISTENERS) do listener:loadMap("map") end
        eq(Searchables.getRecentSearches("map")[1], "wool", "MOD-011 recent searches read when the map loads")
        eq(logged("info: [Searchables] Loaded."), true, "MOD-011 the mod says it is loaded")

        -- leaving the map deletes every box, the markers and the arrow overlay
        local menu, frame, view = makeShop()
        local shopRoot = SearchablesShop.box.root
        IngameMapElement.update(mapElement, 16)
        WheresMyStuff.runSearch("wool", 1)
        IngameMapElement.draw(mapElement)
        local arrow = WheresMyStuffMapSearch.arrowOverlay
        for i = #LISTENERS, 1, -1 do LISTENERS[i]:deleteMap() end
        eq(SearchablesShop.box, nil, "MOD-013 the shop box is gone")
        eq(shopRoot.parent, nil, "MOD-013 and out of the shop's view")
        eq(next(WheresMyStuffMapSearch.boxes), nil, "MOD-013 the map boxes are gone")
        eq(#WheresMyStuff.hotspots, 0, "MOD-013 CMD-010 the markers are removed")
        eq(arrow.deleted, true, "MOD-013 the arrow overlay is deleted")
        eq(WheresMyStuffMapSearch.arrowOverlay, nil, "MOD-013 and forgotten")
        eq(next(SearchablesShop.displayItemCache), nil, "MOD-013 the display items are forgotten")
    ''')
    # 50 items that need nothing are skipped in one frame, then the next one is read
    env = Env(STORE)
    env.run('''
        STORE_ITEMS = {}
        for i = 1, 50 do STORE_ITEMS[i] = {name = "tool " .. i, species = StoreSpecies.HANDTOOL} end
        STORE_ITEMS[51] = {name = "late", species = StoreSpecies.VEHICLE, lazySpecs = {power = 1}}
        STORE_ITEMS[52] = {name = "next", species = StoreSpecies.PLACEABLE}
        for _, listener in ipairs(LISTENERS) do listener:loadMap("map") end
        Searchables:update(16)
        eq(calls("loadSpecs"), 0, "MOD-012 at most 50 items passed in one frame")
        Searchables:update(16)
        eq(calls("loadSpecs"), 1, "MOD-012 then the vehicle without specs")
        eq(STORE_ITEMS[51].specs ~= nil, true, "MOD-012 its specs are read")
        Searchables:update(16)
        eq(calls("loadSpecs"), 2, "MOD-012 a building without specs (it can't be read: specs stay nil)")
        eq(Searchables.isPreloadDone, false, "MOD-012 not done before the end of the list is seen")
        Searchables:update(16)
        eq(Searchables.isPreloadDone, true, "MOD-012 done at the end")
        eq(calls("loadSpecs"), 2, "MOD-012 the unreadable one is not tried again")
        -- the help: only after the map's own help loaded
        HELP_LOADED = nil
        Searchables.loadHelpLines(HelpLineManager.new(), function() return false end)
        eq(HELP_LOADED, nil, "MOD-020 no chapter when the map's help did not load")
    ''')


@test
def test_package_help_and_numbers():
    """The help chapter's pages, and the numbers the README and the help state against the code."""
    root = ET.parse(os.path.join(ROOT, "help", "helpLine.xml")).getroot()
    category = root.find("category")
    check(TEXTS[category.get("title")[len("$l10n_"):]], "Searchables", "MOD-020 the chapter's title")
    check([TEXTS[p.get("title")[len("$l10n_"):]] for p in category.findall("page")],
          ["Shop search", "Shop filters", "Construction search", "Map search", "Fields and selling", "Controls and tips"],
          "MOD-020 the help pages")
    env = Env()
    G = env.lua.globals()
    readme = read("README.md")
    help_texts = " ".join(TEXTS[k] for k in TEXTS if k.startswith("searchables_help_"))
    check(env.lua.eval("Searchables.RECENT_MAX"), 5, "MOD-030 BOX-030 five recent searches in the code")
    check("last five searches" in readme and "last five searches" in help_texts, True, "MOD-030 five in the README and the help")
    check(env.lua.eval("SearchablesShop.MIN_GLOBAL_SEARCH_LENGTH"), 2, "MOD-030 SHOP-050 two letters in the code")
    check("two or more letters" in readme and "two or more letters" in help_texts, True, "MOD-030 two in the README and the help")
    check(env.lua.eval("WheresMyStuffMapSearch.MAX_ARROWS"), 40, "MOD-030 MAP-020 40 arrows in the code")
    check(env.lua.eval("WheresMyStuff.MAX_HOTSPOTS"), 500, "MOD-030 MARK-001 500 markers in the code")
    check("The nearest 40 get arrows; the rest get a marker dot (up to 500)" in readme, True, "MOD-030 40 and 500 in the README")
    check(env.lua.eval("WheresMyStuffMapSearch.LIST_ROWS"), 8, "MOD-030 MAP-030 8 listed in the code")
    check("the nearest 8 matches are listed" in readme, True, "MOD-030 8 in the README")
    check("price per 1000 l" in readme and "price per 1000 l" in help_texts, True, "MOD-030 FIND-050 per 1000 l in the README and the help")

    # MAP-020/MAP-031 as the docs say it: the nearest 40 get an arrow (not every match), a double-click sets the target
    forty = re.compile(r"(?<!\d)40(?!\d)")
    modhub = read("modhub/README.md")
    for doc, name in ((readme, "README"), (modhub, "modhub/README.md")):
        check(re.findall(r"(?i)every match gets an? (?:\**big )?arrow", doc), [], "MOD-031 no 'every match gets an arrow' in the " + name)
    check(len(re.findall(r"nearest 40 matches get an arrow", modhub)), 1, "MOD-031 the nearest 40 in the modhub form text")
    for desc in MODDESC.find("description"):
        check(bool(forty.search(desc.text.split("Changelog")[0])), True, "MOD-031 MAP-020 the nearest 40 in the <%s> description" % desc.tag)
    languages = [e.tag for e in MODDESC.find("description")]
    for lang in languages:
        path = os.path.join(ROOT, "translations", "translation_%s.xml" % lang)
        texts = {e.get("name"): e.get("text") for e in ET.parse(path).getroot().iter("text")}
        check(bool(forty.search(texts["searchables_help_map_intro"])), True, "MOD-031 MAP-020 the nearest 40 in the %s map help" % lang)
    check(env.lua.eval("WheresMyStuffMapSearch.DOUBLE_CLICK_TIME"), 400, "MOD-031 MAP-031 a double-click in the code")
    check("double-click it to make it your navigation target" in TEXTS["searchables_help_map_list"], True,
          "MOD-031 MAP-031 the help says double-click")
    check("again" in TEXTS["searchables_help_map_list"], False, "MOD-031 MAP-031 not 'click it again'")
    check("double-click to make it your navigation target" in readme, True, "MOD-031 MAP-031 the README says double-click")

@test
def test_more_details():
    """Smaller details: displayName, the translated 'used', ties in the order, the Balance panel's search, plates,
    pallet previews, the time of a search, the map box's 250 ms, the console commands' names, every box deleted."""
    env = Env(STORE, WORLD, SCREENS, MAP_SETUP)
    env.run('''
        -- an entry found by its displayName; "used" in the player's language
        eq(Searchables.getEntryText({displayName = "Fence Gate"}), "fence gate", "SHOP-005 an entry's displayName")
        TEXTS.searchables_used = "Gebraucht"
        local used = {storeItem = ITEM.fendt724, concreteItem = {operatingTime = 10}}
        eq(Searchables.matchesEntry(used, Searchables.parseQuery("gebraucht")), true, "SHOP-006 'used' in the player's language")
        eq(Searchables.matchesEntry(used, Searchables.parseQuery("used")), true, "SHOP-006 and in English")
        eq(Searchables.matchesEntry({storeItem = ITEM.fendt724, concreteItem = {price = 5}}, Searchables.parseQuery("used")), false,
            "SHOP-006 an owned item without age or operating time is not used")
        eq(Searchables.matchesEntry({storeItem = ITEM.fendt724, concreteItem = {price = 5}}, Searchables.parseQuery("$<10")), true,
            "SHOP-006 but its own price counts")

        -- equal values: by name
        table.insert(STORE_ITEMS, {name = "Alpha 237", species = StoreSpecies.VEHICLE, xmlFilename = "alpha.xml", showInStore = true,
            price = 1, specs = {power = 237}})
        local names = {}
        for i, displayItem in ipairs(SearchablesShop.findDisplayItems(Searchables.parseQuery("hp>=237 hp<=237"))) do
            names[i] = displayItem.storeItem.name
        end
        eq(table.concat(names, " | "), "724 Vario | Alpha 237", "SHOP-021 equal values in name order")
        table.remove(STORE_ITEMS)

        -- the Balance panel is looked for at most twice a second
        local menu, frame, view, balance = makeShop()
        local box = SearchablesShop.box
        balance:setVisible(false)
        g_time = g_time + 1000
        ShopMenu.update(menu, 16)
        near(box.root.absPosition[1], 0.1 + 0.8 - box:getSize(), "SHOP-032 no Balance panel: the button bar")
        balance:setVisible(true)
        g_time = g_time + 499
        ShopMenu.update(menu, 16)
        near(box.root.absPosition[1], 0.1 + 0.8 - box:getSize(), "SHOP-032 not looked for again within half a second")
        g_time = g_time + 1
        ShopMenu.update(menu, 16)
        near(box.root.absPosition[1], 0.8, "SHOP-032 found again after half a second")

        -- license plates without spaces and underscores too
        VEHICLE.tractor.spec_licensePlates.licensePlateData.characters = {"X", " ", "Y", "_", "9"}
        eq(found("xy9"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-010 a plate without spaces and underscores")
        eq(found("y_9"), "Fendt 724 Vario (fuel 10%, damage 50%)", "FIND-010 a plate as written")
        -- a pallet in the shop's preview is no stock
        VEHICLE.woolSmall.propertyState = VehiclePropertyState.SHOP_CONFIG
        eq(found("wool"), "Wool (Pallet) - 1,500 L", "FIND-020 a pallet shown in the shop is left out")
        VEHICLE.woolSmall.propertyState = VehiclePropertyState.OWNED

        -- a search remembers when it ran
        g_time = 12345
        WheresMyStuff.runSearch("wool", 1)
        eq(WheresMyStuff.searchStartTime, 12345, "MARK-005 when the search ran")

        -- the map box hides after more than 250 ms without its map
        IngameMapElement.update(mapElement, 16)
        local mapBox = WheresMyStuffMapSearch.boxes[mapFrame]
        g_time = g_time + 250
        mapBox.root:update(16)
        eq(mapBox.root.visible, true, "MAP-003 still shown after 250 ms")
        g_time = g_time + 1
        mapBox.root:update(16)
        eq(mapBox.root.visible, false, "MAP-003 hidden after more than 250 ms")

        -- the console commands' names
        for _, listener in ipairs(LISTENERS) do listener:loadMap("map") end
        local commands = {}
        for name in pairs(CONSOLE) do table.insert(commands, name) end
        table.sort(commands)
        eq(table.concat(commands, " "), "searchablesDumpItem searchablesDumpList searchablesDumpUi searchablesMove wmsField wmsFind"
            .. " wmsGoto wmsHide wmsLeftovers wmsList wmsShow wmsSummary wmsTarget", "CMD-001 CMD-010 the commands' names")

        -- leaving the map deletes the construction and controls boxes too
        local construction = ConstructionScreen.new({name = "construction", items = {}, menuEvents = {}})
        local constructionView = El.new()
        g_gui.screens[ConstructionScreen] = constructionView
        ConstructionScreen.update(construction, 16)
        local list = El.new({elements = {El.new({elements = {El.new({text = ""})}})}})
        local settings = InGameMenuSettingsFrame.new({name = "settings", controlsList = list, elements = {El.new()}, sections = {}})
        InGameMenuSettingsFrame.update(settings, 16)
        eq(SearchablesConstruction.box ~= nil and SearchablesControls.box ~= nil, true, "MOD-013 both boxes made")
        for i = #LISTENERS, 1, -1 do LISTENERS[i]:deleteMap() end
        eq(SearchablesConstruction.box, nil, "MOD-013 the construction box is gone")
        eq(#constructionView.elements, 0, "MOD-013 and out of the construction screen")
        eq(SearchablesControls.box, nil, "MOD-013 the controls box is gone")
        eq(#settings.elements[1].elements, 0, "MOD-013 and out of the settings page")
    ''')


@test
def test_edges_found_by_mutations():
    """Edges: the box just above the bottom, left-out words alone on the controls page, the field status's 5 seconds."""
    env = Env(STORE, WORLD)
    env.run('''
        -- the construction box: under the menu would leave less than 8 px to the bottom
        local screen = ConstructionScreen.new({name = "construction", items = {{{{storeItem = ITEM.silo}}}}, menuEvents = {},
            menuBox = El.new({absPosition = {0.02, 0.03 + 8 / 1080 + 0.004}, absSize = {0.2, 0.5}})})
        g_gui.screens[ConstructionScreen] = El.new()
        ConstructionScreen.rebuildData(screen)
        ConstructionScreen.update(screen, 16)
        local _, height = SearchablesConstruction.box:getSize()
        near(height, 0.03, "BUILD-011 the test box's height")
        near(SearchablesConstruction.box.root.absPosition[2], screen.menuBox.absPosition[2] + 0.5 + 8 / 1080,
            "BUILD-011 4 px from the bottom is too close: above the menu")

        -- the controls page: left-out words alone filter
        local function cell() return El.new({elements = {El.new({text = ""}), El.new({text = ""})}}) end
        local list = El.new({elements = {cell()}})
        local frame = InGameMenuSettingsFrame.new({name = "settings", controlsList = list, elements = {El.new()},
            sections = {{title = "Vehicle", rows = {{"Cruise control", "KEY 3"}, {"Lights", "KEY F"}}}}})
        list.dataSource = frame
        InGameMenuSettingsFrame.update(frame, 16)
        SearchablesControls.box.input:setText("-lights"); InGameMenuSettingsFrame.update(frame, 16)
        eq(frame:getNumberOfItemsInSection(list, 1), 1, "CTRL-011 a left-out word alone filters")
        eq(SearchablesControls.box.countText:getText(), "1 of 2", "CTRL-011 CTRL-013 its count")

        -- a field's ground is kept for 5 seconds exactly
        g_time = 100000
        eq(found("5"), "Field 5 (Wheat, ready to harvest, needs lime)", "FIND-064 read")
        FIELD_STATES["-100:0"].growthState = 8
        g_time = 104999
        eq(found("5"), "Field 5 (Wheat, ready to harvest, needs lime)", "FIND-064 still kept after 4.999 s")
        g_time = 105000
        eq(found("5"), "Field 5 (Wheat, withered, needs lime)", "FIND-064 read again after 5 s")

        -- goods to sell or find in storage: by title or by name, only what the price list shows
        table.insert(FILL_TYPES, {name = "CHAFF", title = "Chopped straw", index = #FILL_TYPES + 1})
        local function goods(words)
            local list = {}
            for _, fillType in pairs(WheresMyStuff.findFillTypes(words)) do table.insert(list, fillType.name) end
            table.sort(list)
            return table.concat(list, ",")
        end
        eq(goods({"chaff"}), "CHAFF", "FIND-052 FIND-040 by name")
        eq(goods({"chopped"}), "CHAFF", "FIND-052 FIND-040 by title")
        eq(goods({"pea"}), "PEA", "FIND-052 by part of a word")
        eq(goods({"diesel"}), "", "FIND-052 not what the price list does not show")
        eq(goods({}), "BREAD,CHAFF,FLOUR,LIME,METHANE,PEA,STRAW,WHEAT,WOOL", "FIND-052 FIND-040 no words: every one the price list shows")
    ''')


# ------------------------------------------------------------------------------------------------ run
def main():
    wanted = [a.lower() for a in sys.argv[1:]]
    tests = [t for t in TESTS if not wanted or any(w in t.__name__.lower() for w in wanted)]
    failed = 0
    for func in tests:
        try:
            func()
            print("ok    %s" % func.__name__)
        except Exception as ex:   # a failed check, a Lua error in the mod or in a test
            failed += 1
            print("FAIL  %s: %s" % (func.__name__, str(ex).strip().replace("\n", "\n      ")))
    shutil.rmtree(TMP, ignore_errors=True)
    print("%d tests: %d passed, %d failed (Lua %s, %s)" % (len(tests), len(tests) - failed, failed,
                                                         lua51.LuaRuntime().eval("_VERSION").split()[-1], ROOT))
    return 1 if failed or not tests else 0


if __name__ == "__main__":
    sys.exit(main())
