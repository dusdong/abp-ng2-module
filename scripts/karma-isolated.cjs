// 保留组件套件及超时，用系统分配的回环端口，避免共用 Chrome 调试端口。
module.exports = function (config) {
  require('../projects/abp-ng2-module/karma.conf.js')(config);
  config.set({
    basePath: '../projects/abp-ng2-module',
    hostname: '127.0.0.1',
    listenAddress: '127.0.0.1',
    port: 0,
    reporters: ['dots'],
    browsers: ['IsolatedChrome'],
    customLaunchers: {
      IsolatedChrome: {
        base: 'Chrome',
        flags: [
          '--headless', '--disable-background-networking', '--disable-sync', '--disable-component-update',
          '--use-mock-keychain', '--password-store=basic', '--disable-crash-reporter', '--disable-breakpad',
          '--disable-extensions'
        ]
      }
    }
  });
};
