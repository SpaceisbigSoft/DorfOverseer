-- On-screen panel for the AI Overseer (a DFHack overlay on the main fort
-- screen): what the AI is doing, its last actions and why, the building
-- project, and the co-pilot's questions with Yes/No buttons. Halt/Resume
-- works like Ctrl-Shift-H.
--
-- It's on by default, in the bottom-left corner. Move it with `gui/overlay` (DFHack's overlay editor);
-- hide it with `overlay disable ai-overlay.status`.
--@ module = true

local gui = require('gui')
local widgets = require('gui.widgets')
local overlay = require('plugins.overlay')

local WIDTH = 58
local BODY = 11               -- the rows between the head and the questions
local QUIET_S = 120           -- as the Needs you tab: no word for this long, and what stands below is an old report
local STALE_SECONDS = 30      -- no check-in for this long: the overseer isn't running

-- Looked up once (not every frame); reqscript keeps the same module table
-- even when the file is reloaded.
local STATUS_MODULE = nil
local function status_module()
    if not STATUS_MODULE then
        local ok, m = pcall(reqscript, 'ai-status')
        STATUS_MODULE = ok and m or nil
    end
    return STATUS_MODULE
end

-- (v4) Cached module handles (avoids per-frame reqscript stat() churn).
local CAM_MODULE = nil
local function camera_module()
    if not CAM_MODULE then
        local ok, m = pcall(reqscript, 'ai-camera')
        CAM_MODULE = ok and type(m) == 'table' and m or nil
    end
    return CAM_MODULE
end

local SETTINGS_MODULE = nil
local function settings_module()
    if not SETTINGS_MODULE then
        local ok, m = pcall(reqscript, 'ai-overseer-settings')
        SETTINGS_MODULE = (ok and type(m) == 'table' and type(m.load_settings) == 'function') and m or nil
    end
    return SETTINGS_MODULE
end

local function load_overlay_settings()
    local S = settings_module()
    if S then
        local ok, s = pcall(S.load_settings)
        if ok and type(s) == 'table' then return s end
    end
    return nil
end

local function remote_overlay_state()
    local C = camera_module()
    if not C then return nil, nil, nil end
    local cam = C.CAM
    local rem = type(cam) == 'table' and type(cam.remote) == 'table' and cam.remote or nil
    local clean = type(cam) == 'table' and cam.broadcast_clean or nil
    if rem then
        return rem.overlay_status, rem.overlay_caption, clean
    end
    return nil, nil, clean
end

-- Effective AIStatusOverlay mode: 'full' | 'compact' | 'hidden'.
-- Respects ephemeral CAM.remote.overlay_status / CAM.broadcast_clean first, then settings.overlay_mode.
function effective_overlay_mode()
    local r_status, _, clean = remote_overlay_state()
    if r_status == 'full' or r_status == 'compact' or r_status == 'hidden' then
        return r_status
    end
    if clean == true then return 'hidden' end
    local s = load_overlay_settings()
    local m = s and s.overlay_mode
    if m == 'compact' or m == 'hidden' then return m end
    return 'full'
end

-- Shared helper (also queried by ai-camera-cinema smart framing).
function effective_overlay_hidden()
    return effective_overlay_mode() == 'hidden'
end

-- Effective AICameraCaption visibility.
function caption_enabled()
    local _, r_cap, clean = remote_overlay_state()
    if type(r_cap) == 'boolean' then return r_cap end
    if clean == true then return false end
    local mode = effective_overlay_mode()
    if mode == 'hidden' or mode == 'compact' then return false end
    local s = load_overlay_settings()
    if s and s.camera_caption_in_game == false then return false end
    return true
end

-- Text from the overseer is UTF-8; the game draws CP437.
local function df_text(s)
    if type(s) ~= 'string' then return '' end
    s = s:gsub('\226\128\166', '...')        -- (0.118) CP437 has no ellipsis: a caption cut short ended with "?"
    local ok, t = pcall(dfhack.utf2df, s)
    return ok and t or s
end

local function fit(s, w)
    s = df_text(s)
    if #s <= w then return s end
    s = s:sub(1, w - 3)
    return (s:match('^(.*%S)%s+%S*$') or s) .. '...'      -- (0.112) between two words
end

AIStatusOverlay = defclass(AIStatusOverlay, overlay.OverlayWidget)
AIStatusOverlay.ATTRS{
    desc = 'Shows what the AI Overseer is doing; halt it or answer its questions.',
    default_pos = {x = 1, y = -4},   -- (11 Nov) the bottom-left corner, anchored there when the window is resized (negative y counts from the bottom)
    default_enabled = true,
    viewscreens = 'dwarfmode/Default',
    frame = {w = WIDTH, h = 17},
    overlay_onupdate_max_freq_seconds = 1,
}

function AIStatusOverlay:init()
    local panel = widgets.Panel{
        frame_style = gui.FRAME_MEDIUM,
        frame_background = gui.CLEAR_PEN,
        frame_title = 'AI Overseer',
    }
    local views = {
        -- fixed sizes, no scrolling: the panel must never take the map's keys
        widgets.Label{view_id = 'head', frame = {t = 0, l = 0, r = 9, h = 1},
                      auto_height = false, scroll_keys = {}, text = ''},
        -- (0.104.90) the camera's two buttons, while it runs
        widgets.HotkeyLabel{
            frame = {t = 0, r = 23, w = 6, h = 1}, label = '[Next]', auto_width = false, scroll_keys = {},
            text_pen = COLOR_LIGHTCYAN, visible = function() return self.overlay_mode == 'full' and self:camera_on() end,
            on_activate = function() self:camera('skip') end,
        },
        widgets.HotkeyLabel{
            frame = {t = 0, r = 9, w = 13, h = 1}, auto_width = false, scroll_keys = {},
            label = function() return self.cam_pinned and '[Move on]' or '[Stay here]' end,
            text_pen = COLOR_LIGHTCYAN, visible = function() return self.overlay_mode == 'full' and self:camera_on() end,
            on_activate = function() self:camera('stay') end,
        },
        widgets.HotkeyLabel{
            view_id = 'halt', frame = {t = 0, r = 0, w = 8, h = 1},
            label = '[Halt]', auto_width = false, scroll_keys = {},
            on_activate = function() self:toggle_halt() end,
        },
        widgets.Label{view_id = 'body', frame = {t = 1, l = 0, r = 0, h = BODY},
                      auto_height = false, scroll_keys = {}, text = '',
                      visible = function() return self.overlay_mode == 'full' end},
    }
    -- up to 3 questions from the co-pilot, each with Yes / No
    for i = 1, 3 do
        local row = 11 + i
        table.insert(views, widgets.Label{
            view_id = 'ask' .. i, frame = {t = row, l = 0, r = 12, h = 1},
            auto_height = false, scroll_keys = {}, text = '',
            visible = function() return self.overlay_mode == 'full' and self:pending(i) ~= nil end,
        })
        table.insert(views, widgets.HotkeyLabel{
            frame = {t = row, r = 6, w = 5, h = 1}, label = '[Yes]', auto_width = false, scroll_keys = {},
            text_pen = COLOR_LIGHTGREEN,
            visible = function() return self.overlay_mode == 'full' and self:pending(i) ~= nil end,
            on_activate = function() self:decide(i, true) end,
        })
        table.insert(views, widgets.HotkeyLabel{
            frame = {t = row, r = 0, w = 4, h = 1}, label = '[No]', auto_width = false, scroll_keys = {},
            text_pen = COLOR_LIGHTRED,
            visible = function() return self.overlay_mode == 'full' and self:pending(i) ~= nil end,
            on_activate = function() self:decide(i, false) end,
        })
    end
    panel:addviews(views)
    self.panel = panel
    self.overlay_mode = 'full'
    self:addviews{panel}
    self:refresh()
end

local function camera_status()
    local C = camera_module()
    if not (C and type(C.status) == 'function') then return nil end
    local ok, cam = pcall(C.status)
    return ok and cam or nil
end

function AIStatusOverlay:camera_on()
    local cam = camera_status()
    self.cam_pinned = cam and cam.pinned or false
    return cam ~= nil and cam.mode ~= nil and cam.mode ~= 'off'
end

function AIStatusOverlay:camera(what)
    pcall(function()
        local C = camera_module()
        if not C then return end
        if what == 'skip' then C.skip() else C.stay() end
    end)
    self:refresh()
end

function AIStatusOverlay:pending(i)
    local st = status_module()
    local s = st and st.STATUS
    if not s or type(s.pending) ~= 'table' then return nil end
    local p = s.pending[i]
    if not p then return nil end
    local d = st.DECISIONS[p.id]
    return (d == nil) and p or nil      -- answered: hide it until the overseer acts
end

function AIStatusOverlay:decide(i, yes)
    local p = self:pending(i)
    local st = status_module()
    -- (0.118) only the question that stands there: a new report may have put another in its row since it was drawn
    if p and st and p.id == (self.asked or {})[i] then st.decide(p.id, yes) end
    self:refresh()
end

function AIStatusOverlay:toggle_halt()
    local st = status_module()
    if st then st.set_halted(not st.is_halted()) end
    self:refresh()
end

function AIStatusOverlay:refresh()
    local mode = effective_overlay_mode()
    self.overlay_mode = mode
    if self.panel then self.panel.visible = (mode ~= 'hidden') end
    if mode == 'hidden' then
        if self.frame then self.frame.w, self.frame.h = 1, 1 end
        return
    end
    local st = status_module()
    if not st then return end
    local halted = st.is_halted()
    local s = st.STATUS
    self.subviews.halt:setLabel(halted and '[Resume]' or '[Halt]')
    if mode == 'compact' then
        if self.frame then self.frame.w, self.frame.h = 26, 3 end
        local head
        if halted then
            head = {{text = 'AI: HALTED', pen = COLOR_LIGHTRED}}
        elseif not st.LAST_SEEN or os.time() - st.LAST_SEEN > STALE_SECONDS then
            head = {{text = 'AI: idle', pen = COLOR_GREY}}
        else
            head = {{text = 'AI: ' .. tostring(s and s.mode or 'on'), pen = COLOR_WHITE}}
        end
        self.subviews.head:setText(head)
        if self.frame_parent_rect then self:updateLayout() end
        return
    end
    if self.frame then self.frame.w, self.frame.h = WIDTH, 17 end

    local head
    if halted then
        head = {{text = 'HALTED', pen = COLOR_LIGHTRED}, ' - it only undoes its own locks'}
    elseif not st.LAST_SEEN or os.time() - st.LAST_SEEN > STALE_SECONDS then
        head = {{text = 'not running', pen = COLOR_GREY}, ' - start brain\\overseer.py'}
    elseif not s then
        -- (13c) seen (a status call came) but no report yet: just after a map load
        head = {{text = 'starting', pen = COLOR_GREY}, ' - waiting for the first report'}
    else
        head = {{text = s.mode, pen = COLOR_WHITE}, ' ', {text = s.acting,
                pen = s.acting == 'acting' and COLOR_LIGHTGREEN or COLOR_YELLOW}}
    end
    -- (0.112) what the overseer says of itself is longer than the room left of the camera's buttons
    if self:camera_on() then
        local room = WIDTH - 2 - 29
        local first, rest = head[1], ''
        for i = 2, #head do rest = rest .. (type(head[i]) == 'table' and head[i].text or head[i]) end
        if #first.text + #rest > room then
            rest = rest:sub(1, 3) == ' - ' and '' or fit(rest, room - #first.text)
            head = {first, {text = rest, pen = COLOR_YELLOW}}
        end
    end
    self.subviews.head:setText(head)

    local lines = {}
    local function line(t, pen) table.insert(lines, {text = fit(t, WIDTH - 4), pen = pen}); table.insert(lines, NEWLINE) end
    if s then
        if s.date and (not st.LAST_SEEN or os.time() - st.LAST_SEEN > QUIET_S) then
            line('As it was on ' .. s.date .. ':', COLOR_GREY)      -- (0.118) a matter settled since still stands here
        end
        if s.ai then line(s.ai, COLOR_GREY) end
        local todo = s.todo or {}
        if #todo > 0 then
            line(('Needs you (%d, Ctrl-Shift-O): %s'):format(#todo, todo[1]), COLOR_LIGHTMAGENTA)
        end
        for _, b in ipairs(s.building or {}) do line('Building: ' .. b, COLOR_CYAN) end
        -- (0.104.88) what the camera director shows
        local cam = camera_status()
        cam = cam and cam.mode ~= 'off' and cam.showing and cam or nil
        -- (0.118) the actions take the rows the rest leaves (two at least): with a Needs you, two levels and
        -- two notes the camera's lines were below the panel's edge, never drawn
        local room = BODY - #lines // 2 - #(s.notes or {}) - (cam and 2 or 0) - 1
        if #(s.last or {}) > 0 then line('Last actions:', COLOR_GREY) end
        for i, t in ipairs(s.last or {}) do
            if i <= room then line(' ' .. t) end
        end
        for _, n in ipairs(s.notes or {}) do line('Note: ' .. n, COLOR_YELLOW) end
        if cam then
            line('Camera: ' .. cam.showing .. (cam.held and (' (waiting: ' .. cam.held .. ')') or ''), COLOR_LIGHTCYAN)
            line(('  %s next, %s stay (tab Camera)'):format(
                cam.keys and cam.keys.skip or '', cam.keys and cam.keys.stay or ''), COLOR_GREY)
        end
    else
        line('Waiting for the overseer to report.', COLOR_GREY)
    end
    self.subviews.body:setText(lines)
    self.asked = {}
    for i = 1, 3 do
        local p = self:pending(i)
        self.asked[i] = p and p.id or nil
        self.subviews['ask' .. i]:setText(p and {{text = fit('Ask: ' .. p.text, WIDTH - 16), pen = COLOR_WHITE}} or '')
    end
    if self.frame_parent_rect then self:updateLayout() end
end

-- Clicks anywhere on the panel stay on the panel (not on the map below).
function AIStatusOverlay:onInput(keys)
    if self.overlay_mode == 'hidden' or effective_overlay_hidden() then return false end
    if AIStatusOverlay.super.onInput(self, keys) then return true end
    if keys._MOUSE_L and self:getMousePos() then return true end
end

function AIStatusOverlay:render(dc)
    if self.overlay_mode == 'hidden' or effective_overlay_hidden() then return end
    if AIStatusOverlay.super and AIStatusOverlay.super.render then
        return AIStatusOverlay.super.render(self, dc)
    end
end

function AIStatusOverlay:overlay_onupdate()
    -- (0.105.48, K3) CRITICAL INVARIANT: the away watcher's timer runs every 1s
    -- unconditionally even when overlay rendering is suppressed ('hidden').
    local st = status_module()
    if st and st.away_watch_start then pcall(st.away_watch_start) end
    self:refresh()
end

-- (0.104.90) The camera's caption: what it shows, in large letters across the
-- top of the map for a few seconds after each move (and the why below it).
AICameraCaption = defclass(AICameraCaption, overlay.OverlayWidget)
AICameraCaption.ATTRS{
    desc = 'The camera director\'s caption: what the view is showing.',
    default_pos = {x = 1, y = 1},
    default_enabled = true,
    viewscreens = 'dwarfmode/Default',
    frame = {w = 1, h = 1},
    overlay_onupdate_max_freq_seconds = 0.5,
}

local CAPTION_PEN = nil
local SUB_PEN = nil

function AICameraCaption:overlay_onupdate()
    if not caption_enabled() then self.cap = nil; return end
    local cam = camera_status()
    self.cap = cam and cam.mode ~= 'off' and cam.caption or nil
end

function AICameraCaption:render(dc)
    if not caption_enabled() then return end
    local c = self.cap
    if not c or not c.text then return end
    CAPTION_PEN = CAPTION_PEN or dfhack.pen.parse{fg = COLOR_WHITE, bg = COLOR_BLUE, bold = true}
    SUB_PEN = SUB_PEN or dfhack.pen.parse{fg = COLOR_LIGHTCYAN, bg = COLOR_BLACK}
    local w = dfhack.screen.getWindowSize()
    local function centred(text, y, pen)
        text = ' ' .. fit(text, w - 20) .. ' '
        dfhack.screen.paintString(pen, math.max(0, (w - #text) // 2), y, text)
    end
    centred(c.text, 3, CAPTION_PEN)
    if c.sub then centred(c.sub, 4, SUB_PEN) end
end

OVERLAY_WIDGETS = {status = AIStatusOverlay, caption = AICameraCaption}
