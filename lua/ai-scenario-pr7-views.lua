--@module = true
PART_VERSION = '0.110.0'

local function R() return reqscript('ai-scenario-pr7-read') end

local function color(mat_type, mat_index)
    local mat = dfhack.matinfo.decode(mat_type, mat_index)
    local id = mat and mat.material.state_color.Solid
    local c = id and df.descriptor_color.find(id)
    if not c then return nil end
    return ('%.3f,%.3f,%.3f'):format(c.red, c.green, c.blue)
end

local function candidate()
    local stock = {}
    for _, it in ipairs(df.global.world.items.other.BOULDER) do
        local f = it.flags
        if not (f.foreign or f.trader or f.removed or f.forbid or f.in_job or f.garbage_collect) then
            stock[it.mat_type .. ':' .. it.mat_index] = true
        end
    end
    for _, z in ipairs(R().zones('ZONE_DINING_HALL')) do
        local mask = R().fingerprint(z)
        if mask then
            local first
            for _, p in ipairs(R().mask(z)) do
                local b = dfhack.constructions.findAtTile(p)
                if b and R().floor(p) and not R().thing(p) and stock[b.mat_type .. ':' .. b.mat_index] then
                    local rgb = color(b.mat_type, b.mat_index)
                    if rgb then
                        local one = {p = p, rgb = rgb, mat_type = b.mat_type, mat_index = b.mat_index}
                        if first and first.rgb ~= one.rgb then return z, mask, first, one end
                        first = first or one
                    end
                end
            end
        end
    end
end

palette = {}
function palette.anchor()
    local z, mask, first, second = candidate()
    if not z then return nil, 'no single dining mask has two distinct native constructed floor colors with local spare stone' end
    -- Two color plans for exactly the same cells. Only the first already exists on the map.
    return {zone = z.id, mask = mask, installed = {first, second}, swapped = {second, first},
            witness = {zone = z.id, x1 = first.p.x, y1 = first.p.y, x2 = second.p.x, y2 = second.p.y, z = z.z,
                       first_rgb = first.rgb, second_rgb = second.rgb}}
end

function palette.read(a)
    local z = R().fixed(a)
    if not z then return nil, 'the palette comparison lost its fixed native room floor' end
    local colors = {}
    for _, swatch in ipairs(a.installed) do
        local p = swatch.p
        local b = dfhack.constructions.findAtTile(p)
        if not b or not R().floor(p) or R().thing(p) then return nil, 'an installed swatch or its clear route changed' end
        local rgb = color(b.mat_type, b.mat_index)
        if rgb ~= swatch.rgb or b.mat_type ~= swatch.mat_type or b.mat_index ~= swatch.mat_index then
            return nil, 'an installed material no longer matches its native baseline'
        end
        colors[rgb] = true
    end
    return {zone = z.id, local_colors = R().count(colors), same_ground = 1, plans = #a.swapped}
end

map_markers = {beat = 5}  -- a guess for waiting on rendered frames and native zoom

function map_markers.anchor()
    local gui, guidm = require('gui'), require('gui.dwarfmode')
    local parent = dfhack.gui.getCurViewscreen(true)
    if not df.viewscreen_dwarfmodest:is_instance(parent) then return nil, 'the top screen is not the normal fortress view' end
    local home = reqscript('ai-gates').fort_interior()
    if not home or not home.x then return nil, 'no public mapped fort entrance or hall can anchor the marker' end
    local p = R().pos(home.x, home.y, home.z)
    local t = reqscript('ai-builder').tile_info(p.x, p.y, p.z)
    if not t or t.hidden then return nil, 'the intended marker tile is hidden or unreadable' end
    local map = guidm.Viewport.get()
    local tile = dfhack.screen.findGraphicsTile('CURSORS', 4, 3)
    if dfhack.screen.inGraphicsMode() and not tile then return nil, 'the native graphics marker tile could not be read' end
    return {gui = gui, guidm = guidm, parent = parent, p = p, original = map, tile = tile,
            witness = {x = p.x, y = p.y, z = p.z}, aligned = 0, hidden = 0, phase = 'normal', waited = 0}
end

local function size(vp) return vp.width .. 'x' .. vp.height end

function map_markers.start(a)
    local gui, guide = a.gui, a.guidm
    a.original:centerOn(a.p):set()
    a.normal = size(guide.Viewport.get())
    a.ui_width, a.ui_height = dfhack.screen.getWindowSize()
    local Screen = defclass(nil, gui.ZScreen)
    Screen.ATTRS{focus_path = 'round3/civic-probe', initial_pause = false, force_pause = false}
    function Screen:onRenderFrame(dc)
        dc:seek(0, 0):string('DFHack civic probe')
        local ok, err = pcall(function()
            local vp = guide.Viewport.get()
            local w, h = dfhack.screen.getWindowSize()
            if w ~= a.ui_width or h ~= a.ui_height or not vp:isVisibleXY(a.p) then return end
            local pixel = vp:tileToScreen(a.p)
            local before = dfhack.screen.readTile(pixel.x, pixel.y, true)
            if not before then return end
            local function marker(p)
                if p.x == a.p.x and p.y == a.p.y and p.z == a.p.z then return {fg = 5}, 'X', a.tile end
            end
            local same = a.tile and before.tile == a.tile or not a.tile and before.ch == 88 and before.fg == 5
            if same then return end
            guide.renderMapOverlay(marker, {x1 = a.p.x, x2 = a.p.x, y1 = a.p.y, y2 = a.p.y})
            local after = dfhack.screen.readTile(pixel.x, pixel.y, true)
            if vp:isVisible(a.p) and pixel.z == 0 then
                if after and (a.tile and after.tile == a.tile or not a.tile and after.ch == 88 and after.fg == 5) then
                    local zoom = size(vp)
                    if a.phase == 'normal' and zoom == a.normal then a.aligned = 1 end
                    if a.phase == 'zoom' and zoom ~= a.normal then a.aligned = 2 end
                end
            elseif a.phase == 'other' and vp.z == a.other_z and vp.z ~= a.p.z and after
                    and before.ch == after.ch and before.tile == after.tile and before.fg == after.fg then
                a.hidden = 1
            end
        end)
        if not ok then a.fault = tostring(err):sub(1, 150) end
    end
    local screen = Screen{}
    local ok, err = pcall(screen.show, screen, a.parent)
    if not ok then a.original:set(); return nil, 'the native probe overlay was refused: ' .. tostring(err):sub(1, 120) end
    a.screen = screen
    return true
end

function map_markers.stop(a)
    local screen = a.screen
    if not screen then return end
    if a.zoom_sent then
        pcall(function()
            if size(a.guidm.Viewport.get()) ~= a.normal then a.gui.simulateInput(a.parent, 'ZOOM_IN') end
        end)
    end
    pcall(function() a.original:set() end)
    if pcall(function() screen:dismiss() end) then a.screen = nil end
end

function map_markers.read(a)
    if a.fault then return nil, 'native marker readback failed: ' .. a.fault end
    if not a.screen:isActive() then return nil, 'the native probe view closed before it was read' end
    a.waited = a.waited + 1
    if a.waited > 120 then return nil, 'the map buffer did not provide the required zoom and z-level readbacks' end -- a guess
    if a.phase == 'normal' and a.aligned == 1 then
        a.phase, a.zoom_sent = 'zoom', true
        a.gui.simulateInput(a.parent, 'ZOOM_OUT')
    elseif a.phase == 'zoom' and a.aligned == 2 then
        local p = a.p
        local other = R().pos(p.x, p.y, p.z + 1)
        if not dfhack.maps.isValidTilePos(other) then other.z = p.z - 1 end
        if not dfhack.maps.isValidTilePos(other) then return nil, 'there is no second map level at the marker coordinates' end
        a.phase, a.other_z = 'other', other.z
        a.guidm.Viewport.get():centerOn(other):set()
    end
    return {x = a.p.x, y = a.p.y, z = a.p.z, aligned_zooms = a.aligned, normal_zoom = a.aligned > 0 and 1 or 0,
            hidden_wrong_z = a.hidden}, nil, a.hidden == 1
end
