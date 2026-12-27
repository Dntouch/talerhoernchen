import {ZxcvbnFactory} from '@zxcvbn-ts/core'
import * as common from '@zxcvbn-ts/language-common'
import * as de from '@zxcvbn-ts/language-de'

const meter = new ZxcvbnFactory({
  translations:de.translations,
  graphs:common.adjacencyGraphs,
  dictionary:{...common.dictionary,...de.dictionary},
})
export function strength(password) {
  return meter.check(password.slice(0,100), ['Talerhörnchen', 'Talerhoernchen', 'Home Assistant']).score
}
