// OpenAI Codex generated this asset for WhatDoTheySee.
function setupSquirrel() {
  const grove = document.querySelector(".grove")
  const squirrel = grove.querySelector(".squirrel")
  const nuts = Array.from(grove.querySelectorAll(".nut"), button => ({ button }))
  const still = matchMedia("(prefers-reduced-motion: reduce)")
  const clamp = (n, min, max) => Math.min(max, Math.max(min, n))
  let width, scale, x, facing, target, held, seat, drag, frame, lastTime

  const back = squirrel.querySelector(".back")
  const tail = squirrel.querySelector(".sweep")
  const shadow = squirrel.querySelector(".ground")
  const legs = squirrel.querySelectorAll("#pose-running path")
  const paws = squirrel.querySelectorAll('#pose-running use[href="#stride-paw"]')
  const front = [[20,136], [36,136], [52,136], [60,124], [48,120], [32,116], [20,112], [12,120]]
  const rear = [[120,116], [92,120], [68,128], [80,136], [96,136], [112,136], [132,120], [136,112]]
  const lift = [0, 4, 4, 4, 0, -4, -8, -8]
  let distance = 0
  let speed = 0

  function stride(step) {
    distance = (distance + step / scale) % 128
    const phase = distance / 16
    const i = Math.floor(phase)
    const mix = (a, b) => a + (b - a) * (phase - i)
    const y = mix(lift[i], lift[(i + 1) % 8])
    back.setAttribute("transform", `translate(0 ${y})`)
    tail.setAttribute("transform", `translate(0 ${mix(lift[(i + 6) % 8], lift[(i + 7) % 8])})`)
    shadow.style.transform = `scaleX(${1 + Math.min(0, y) / 32})`

    function leg(index, hip, track, offset = 0) {
      const from = track[(i + offset) % 8]
      const to = track[(i + offset + 1) % 8]
      const px = mix(from[0], to[0])
      const py = mix(from[1], to[1])
      const top = 100 + y
      const joint = (hip + px) / 2 + (index % 2 ? -8 : 8)
      const bend = Math.min(top + 20, py - 4)
      legs[index].setAttribute("d", `M${hip} ${top} Q${joint} ${bend} ${px} ${py - 6}`)
      paws[index].setAttribute("transform", `translate(${px} ${py})`)
    }

    leg(0, 48, front, 7)
    leg(1, 92, rear, 7)
    leg(2, 52, front)
    leg(3, 96, rear)
  }

  function reset() {
    cancelAnimationFrame(frame)
    speed = distance = 0
    seat = drag = frame = null
    width = grove.clientWidth
    scale = grove.clientHeight / 144
    x = width - 136 * scale
    facing = 1
    held = target = nuts[0]
    nuts.forEach((nut, i) => {
      Object.assign(nut, { x: x - 64 * scale - 43 * i, y: 14, vx: 0, vy: 0, angle: i * 90 })
    })
    grove.classList.remove("settled")
    draw()
    grove.classList.add("ready")
  }

  function draw(step = 0) {
    squirrel.style.transform = `translateX(${x - 86 * scale}px) scaleX(${facing})`
    const running = step > 0 && (!held || seat !== null)
    if (running) stride(step)
    else shadow.style.transform = ""
    squirrel.classList.toggle("running", running)
    squirrel.classList.toggle("carrying", running && !!held)
    squirrel.classList.toggle("eating", !!held && seat === null)
    if (held) {
      held.x = x - facing * (running ? 73 : 64) * scale
      held.y = (running ? 30 : 15) * scale
    }
    for (const nut of nuts) {
      nut.button.classList.toggle("held", nut === held)
      nut.button.style.transform = `translate(${nut.x - 22}px, ${22 - nut.y - 10 * scale}px) rotate(${nut.angle}deg)`
    }
  }

  function bounce(nut, dt) {
    nut.vy -= 1650 * dt
    nut.y += nut.vy * dt
    nut.x += nut.vx * dt
    nut.angle += nut.vx * dt * 3
    if (nut.x < 22 || nut.x > width - 22) {
      nut.x = clamp(nut.x, 22, width - 22)
      nut.vx *= -0.6
    }
    if (nut.y < 14) {
      nut.y = 14
      nut.vy = nut.vy < -100 ? -nut.vy * 0.38 : 0
      nut.vx *= nut.vy ? 0.7 : Math.exp(-7 * dt)
      if (Math.abs(nut.vx) < 8) nut.vx = 0
    }
  }

  function clearSeat() {
    const card = document.querySelector("main").getBoundingClientRect()
    const margin = 124 * scale
    if (card.bottom < grove.getBoundingClientRect().top) return x
    if (x < card.left - margin || x > card.right + margin) return x
    return x < width / 2 ? card.left - margin : card.right + margin
  }

  function settle() {
    const card = document.querySelector("main").getBoundingClientRect()
    const besideCard = card.bottom > grove.getBoundingClientRect().bottom - 48
    let spots = []
    for (let pos = 24; pos <= width - 24; pos += 10) {
      if (besideCard && pos > card.left - 22 && pos < card.right + 22) continue
      if (Math.abs(pos - x) > 116 * scale + 16) spots.push(pos)
    }
    for (const nut of nuts) {
      if (nut === held) continue
      const nearest = spots.sort((a, b) => Math.abs(a - nut.x) - Math.abs(b - nut.x))[0]
      if (nearest === undefined) break
      nut.x = nearest
      nut.angle = Math.round(nut.angle / 90) * 90
      spots = spots.filter(pos => Math.abs(pos - nearest) >= 40)
    }
    grove.classList.add("settled")
  }

  function chase(time) {
    const dt = clamp((time - lastTime) / 1000, 0, 0.035)
    lastTime = time
    for (const nut of nuts) {
      if (nut !== held) bounce(nut, dt)
    }

    const reach = seat === null ? 64 * scale : 0
    const margin = 124 * scale
    const dx = (seat ?? target.x) - x
    const goal = clamp(x + Math.sign(dx) * Math.max(0, Math.abs(dx) - reach), margin, width - margin)
    const remaining = Math.abs(goal - x)
    const maxSpeed = Math.min(530 * scale, width * 0.9)
    speed = Math.min(speed + 2900 * dt, maxSpeed, Math.sqrt(5800 * remaining))
    const step = remaining < 3 ? remaining : Math.min(remaining, speed * dt)
    if (step > 0) {
      facing = Math.sign(x - goal)
      x -= facing * step
    } else if (Math.abs(dx) > 12 * scale) {
      facing = -Math.sign(dx)
    }

    if (!held && remaining === step && target.y === 14 && !target.vx && !target.vy) {
      held = target
      const clear = clearSeat()
      if (Math.abs(clear - x) > 1) seat = clear
    }
    if (seat !== null && Math.abs(x - seat) < 1) {
      facing = x < width / 2 ? -1 : 1
      seat = null
    }
    if (!held || seat !== null || nuts.some(n => n !== held && (n.vx || n.vy || n.y > 14))) {
      frame = requestAnimationFrame(chase)
    } else {
      settle()
    }
    draw(step > 1 ? step : 0)
  }

  function pick(nut) {
    cancelAnimationFrame(frame)
    grove.classList.remove("settled")
    speed = distance = 0
    held = seat = null
    target = nut
    nut.vx = nut.vy = 0
  }

  function toss(nut, click) {
    drag = null
    if (click) {
      const direction = nut.x > width / 2 ? -1 : 1
      nut.vx = direction * Math.min(1100, width * 0.62)
      nut.vy = 630
    }
    if (still.matches) {
      if (click) nut.x = width - nut.x
      facing = nut.x < width / 2 ? 1 : -1
      x = clamp(nut.x + facing * 64 * scale, 124 * scale, width - 124 * scale)
      x = clearSeat()
      for (const item of nuts) item.y = 14
      held = nut
      settle()
      draw()
      return
    }
    lastTime = performance.now()
    frame = requestAnimationFrame(chase)
  }

  for (const nut of nuts) {
    const button = nut.button
    button.onpointerdown = event => {
      if (drag || event.button !== 0) return
      button.setPointerCapture(event.pointerId)
      pick(nut)
      drag = { id: event.pointerId, x: event.clientX, y: event.clientY, time: event.timeStamp, moved: false }
      draw()
    }

    button.onpointermove = event => {
      if (drag?.id !== event.pointerId) return
      const dx = event.clientX - drag.x
      const dy = event.clientY - drag.y
      if (!drag.moved && Math.hypot(dx, dy) < 4) return
      const dt = Math.max(8, event.timeStamp - drag.time) / 1000
      nut.x = clamp(nut.x + dx, 22, width - 22)
      nut.y = clamp(nut.y - dy, 14, grove.getBoundingClientRect().bottom - 30)
      nut.vx = clamp(dx / dt, -1550, 1550)
      nut.vy = clamp(-dy / dt, -950, 950)
      Object.assign(drag, { x: event.clientX, y: event.clientY, time: event.timeStamp, moved: true })
      draw()
    }

    button.onpointerup = event => {
      if (drag?.id !== event.pointerId) return
      if (event.timeStamp - drag.time > 80) nut.vx = nut.vy = 0
      toss(nut, !drag.moved)
    }
    button.onlostpointercapture = event => {
      if (drag?.id === event.pointerId) toss(nut, false)
    }
    button.onclick = event => {
      if (event.detail === 0 && !drag) {
        pick(nut)
        toss(nut, true)
      }
    }
  }

  new ResizeObserver(() => {
    if (width !== grove.clientWidth || scale !== grove.clientHeight / 144) reset()
  }).observe(grove)
  still.addEventListener("change", reset)
  reset()
}

setupSquirrel()
