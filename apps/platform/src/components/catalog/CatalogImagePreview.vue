<script setup lang="ts">
import {computed, onBeforeUnmount, ref, watch} from 'vue'

export interface CatalogPreviewImage {
  url: string
  caption: string
  secret?: boolean
}

const props = defineProps<{
  modelValue: boolean
  images: CatalogPreviewImage[]
  startIndex: number
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
}>()

const index = ref(0)
const scale = ref(1)
const current = computed(() => props.images[index.value] || null)
const canSwitch = computed(() => props.images.length > 1)

const close = (): void => emit('update:modelValue', false)
const clampScale = (value: number): number => Math.min(3, Math.max(0.5, Number(value.toFixed(2))))

const step = (delta: number): void => {
  if (!canSwitch.value || !props.images.length) return
  index.value = (index.value + delta + props.images.length) % props.images.length
  scale.value = 1
}

const onWheel = (event: WheelEvent): void => {
  event.preventDefault()
  scale.value = clampScale(scale.value + (event.deltaY > 0 ? -0.15 : 0.15))
}

const onKeydown = (event: KeyboardEvent): void => {
  if (event.key === 'Escape') close()
  else if (event.key === 'ArrowLeft') step(-1)
  else if (event.key === 'ArrowRight') step(1)
}

watch(() => props.modelValue, (open) => {
  if (open) {
    index.value = Math.min(Math.max(0, props.startIndex), Math.max(0, props.images.length - 1))
    scale.value = 1
    document.addEventListener('keydown', onKeydown)
  } else {
    document.removeEventListener('keydown', onKeydown)
  }
}, {immediate: true})

onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="modelValue && current" class="catalog-preview" @click.self="close">
      <header class="catalog-preview__bar">
        <div class="catalog-preview__title">
          <b>{{ current.caption }}</b>
          <span v-if="current.secret" class="catalog-preview__badge">隐藏 / 惊喜款</span>
          <span class="catalog-preview__count">{{ index + 1 }} / {{ images.length }}</span>
        </div>
        <div class="catalog-preview__tools">
          <button type="button" title="缩小" @click="scale = clampScale(scale - 0.2)">－</button>
          <span class="catalog-preview__scale">{{ Math.round(scale * 100) }}%</span>
          <button type="button" title="放大" @click="scale = clampScale(scale + 0.2)">＋</button>
          <button type="button" title="重置缩放" @click="scale = 1">重置</button>
          <button type="button" class="catalog-preview__close" title="关闭" @click="close">✕</button>
        </div>
      </header>

      <div class="catalog-preview__stage" @wheel="onWheel" @click.self="close">
        <button
            v-if="canSwitch"
            type="button"
            class="catalog-preview__nav catalog-preview__nav--prev"
            title="上一张"
            @click="step(-1)"
        >
          ‹
        </button>
        <img
            :src="current.url"
            :alt="current.caption"
            class="catalog-preview__img"
            :style="{transform: `scale(${scale})`}"
            @dblclick="scale = 1"
        >
        <button
            v-if="canSwitch"
            type="button"
            class="catalog-preview__nav catalog-preview__nav--next"
            title="下一张"
            @click="step(1)"
        >
          ›
        </button>
      </div>

      <footer v-if="canSwitch" class="catalog-preview__thumbs">
        <button
            v-for="(image, i) in images"
            :key="`${i}-${image.url.slice(0, 48)}`"
            type="button"
            class="catalog-preview__thumb"
            :class="{'is-active': i === index}"
            :title="image.caption"
            @click="index = i; scale = 1"
        >
          <img :src="image.url" :alt="image.caption" loading="lazy">
        </button>
      </footer>
    </div>
  </Teleport>
</template>

<style scoped>
.catalog-preview {
  position: fixed; inset: 0; z-index: 3000;
  display: flex; flex-direction: column;
  background: rgba(10, 10, 14, .88);
  color: #f5f5f7;
}
.catalog-preview__bar {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  padding: 14px 22px; flex: none;
}
.catalog-preview__title {
  display: flex; align-items: center; gap: 10px; min-width: 0;
  font-size: 14px;
}
.catalog-preview__title b { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.catalog-preview__badge {
  flex: none; font-size: 11px; padding: 2px 8px; border-radius: 999px;
  background: #b45309; color: #fff;
}
.catalog-preview__count { flex: none; font-size: 12px; opacity: .7; }
.catalog-preview__tools { display: flex; align-items: center; gap: 8px; flex: none; }
.catalog-preview__tools button {
  border: 0; cursor: pointer; border-radius: 6px;
  padding: 5px 10px; font-size: 13px;
  background: rgba(255, 255, 255, .14); color: #f5f5f7;
}
.catalog-preview__tools button:hover { background: rgba(255, 255, 255, .26); }
.catalog-preview__scale { font-size: 12px; min-width: 42px; text-align: center; opacity: .8; }
.catalog-preview__close { background: rgba(229, 9, 20, .75) !important; }

.catalog-preview__stage {
  position: relative; flex: 1; min-height: 0;
  display: flex; align-items: center; justify-content: center;
  padding: 8px 64px;
}
.catalog-preview__img {
  max-width: 100%; max-height: 100%; object-fit: contain;
  border-radius: 8px; cursor: zoom-in;
  transition: transform .18s ease;
}
.catalog-preview__nav {
  position: absolute; top: 50%; transform: translateY(-50%);
  width: 44px; height: 44px; border-radius: 50%; border: 0; cursor: pointer;
  font-size: 28px; line-height: 1;
  background: rgba(255, 255, 255, .16); color: #fff;
}
.catalog-preview__nav:hover { background: rgba(255, 255, 255, .3); }
.catalog-preview__nav--prev { left: 12px; }
.catalog-preview__nav--next { right: 12px; }

.catalog-preview__thumbs {
  display: flex; gap: 8px; overflow-x: auto; flex: none;
  padding: 12px 22px 18px; justify-content: center;
}
.catalog-preview__thumb {
  width: 56px; height: 56px; flex: none; padding: 0; cursor: pointer;
  border: 2px solid transparent; border-radius: 8px; overflow: hidden;
  background: rgba(255, 255, 255, .1);
}
.catalog-preview__thumb.is-active { border-color: #e50914; }
.catalog-preview__thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
</style>
