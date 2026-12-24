// Headless protocol client for 1.21.1 and 1.20.1. It speaks the same JSON lines as the 26.3 client
// (tools/protocol-client/ObClient.java), so the test scenarios do not care which one they drive.
'use strict'
const mineflayer = require('mineflayer')
const conversions = require('mineflayer/lib/conversions')
const readline = require('readline')
const { Vec3 } = require('vec3')

const [, , username, version, port] = process.argv
const bot = mineflayer.createBot({
  host: '127.0.0.1', port: Number(port), username, version, auth: 'offline', checkTimeoutInterval: 300000
})

const send = (message) => process.stdout.write(JSON.stringify(message) + '\n')
let commandNames = []
let chunksReceived = 0
let experience = { level: 0, total: 0 }

bot._client.on('declare_commands', (packet) => {
  const root = packet.nodes[packet.rootIndex]
  commandNames = root.children.map((i) => packet.nodes[i].extraNodeData && packet.nodes[i].extraNodeData.name)
})
bot._client.on('map_chunk', () => { chunksReceived++ })
bot._client.on('experience', (packet) => { experience = { level: packet.level, total: packet.totalExperience } })
bot._client.on('game_state_change', (packet) => {
  if (packet.reason === 4 || packet.reason === 'win_game') send({ event: 'win_game' })
})
bot.once('spawn', () => {
  // Like the 26.3 client, this one does not simulate movement: the server decides where it stands.
  bot.physicsEnabled = false
  send({ event: 'spawn' })
})
bot.on('messagestr', (text) => send({ event: 'message', text }))
bot.on('kicked', (reason) => send({ event: 'kicked', reason: JSON.stringify(reason) }))
bot.on('error', (error) => send({ event: 'error', error: String(error) }))
bot.on('end', (reason) => { send({ event: 'end', reason }); process.exit(0) })

const vec = (p) => new Vec3(p[0], p[1], p[2])
const faces = { down: 0, up: 1, north: 2, south: 3, west: 4, east: 5 }

const stacks = () => bot.inventory.slots
  .map((item, slot) => (item ? [slot, item.name, item.count] : null))
  .filter(Boolean)

function useOn(m) {
  bot._client.write('block_place', {
    hand: 0,
    location: vec(m.pos),
    direction: faces[(m.face || 'up').toLowerCase()],
    cursorX: 0.5,
    cursorY: 1.0,
    cursorZ: 0.5,
    insideBlock: false,
    worldBorderHit: false,
    sequence: 0
  })
  return true
}

const operations = {
  state: () => ({
    position: bot.entity.position.toArray(),
    dimension: 'minecraft:' + String(bot.game.dimension).replace(/^minecraft:/, ''),
    health: bot.health,
    gameMode: String(bot.game.gameMode).toUpperCase(),
    commands: commandNames,
    chunksReceived,
    items: bot.inventory.items().map((i) => i.name),
    xpLevel: experience.level,
    xpTotal: experience.total,
    stacks: stacks()
  }),
  block: (m) => {
    const block = bot.blockAt(vec(m.pos))
    return block ? { name: block.name, properties: block.getProperties() } : null
  },
  blocks: (m) => m.positions.map((p) => { const b = bot.blockAt(vec(p)); return b ? b.name : null }),
  dig: async (m) => {
    await bot.dig(bot.blockAt(vec(m.pos)), true)
    return true
  },
  equip: (m) => {
    for (let slot = 36; slot <= 44; slot++) {
      const item = bot.inventory.slots[slot]
      if (item && item.name === m.item) {
        bot.setQuickBarSlot(slot - 36)
        return true
      }
    }
    throw new Error('no ' + m.item)
  },
  place: useOn,
  activate: useOn,
  look: (m) => {
    bot.look(conversions.fromNotchianYaw(m.yaw), conversions.fromNotchianPitch(m.pitch || 0), true)
    return true
  },
  respawn: () => { bot._client.write('client_command', { actionId: 0 }); return true },
  walk: () => { throw new Error('this client does not simulate movement') },
  chat: (m) => { bot.chat(m.text); return true },
  quit: () => { setTimeout(() => bot.quit(), 50); return true }
}

readline.createInterface({ input: process.stdin }).on('line', async (line) => {
  const message = JSON.parse(line)
  try {
    send({ id: message.id, result: await operations[message.op](message) })
  } catch (error) {
    send({ id: message.id, error: String((error && error.message) || error) })
  }
})
