import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    environment: 'node',
    env: { NEURON_OWNER: 'Giani' }, // the fixtures' owner; owner.test.js covers the default and the config file
    include: ['tests/**/*.test.js'],
  },
});
