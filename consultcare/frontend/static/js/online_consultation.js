(function () {
  class ConsultCareCall {
    constructor(options) {
      this.options = options;
      this.room = null;
      this.socket = null;
      this.appointmentId = null;
      this.joined = false;
      this.muted = false;
      this.cameraEnabled = false;
    }

    setStatus(message) {
      const el = document.getElementById(this.options.statusId || 'lk-status');
      if (el) el.textContent = message;
    }

    appendMessage(sender, message, own) {
      [this.options.chatId || 'lk-chat', this.options.doctorChatId].filter(Boolean).forEach(id => {
        const chat = document.getElementById(id);
        if (!chat) return;
        const div = document.createElement('div');
        div.className = 'chat-message ' + (own ? 'sent' : 'received');
        div.innerHTML = '<strong>' + esc(sender || 'Participant') + '</strong><br>' + esc(message);
        chat.appendChild(div);
        chat.scrollTop = chat.scrollHeight;
      });
    }

    attachTrack(track, elementId) {
      const element = document.getElementById(elementId);
      if (!element || !track) return;
      element.innerHTML = '';
      const media = track.attach();
      media.style.width = '100%';
      media.style.height = '100%';
      media.style.objectFit = 'cover';
      element.appendChild(media);
    }

    setupSocket() {
      if (!window.io) return;
      this.socket = window.io();
      this.socket.on('receive_message', payload => {
        this.appendMessage(payload.sender, payload.message, payload.sender_type === this.options.role);
      });
      this.socket.on('system_message', payload => this.setStatus(payload.message || ''));
    }

    async start(appointmentId, mode) {
      if (this.joined) {
        showToast('Already connected to this consultation.', 'warning');
        return;
      }
      if (!window.LivekitClient) {
        showToast('LiveKit client SDK could not be loaded.', 'error');
        return;
      }
      this.appointmentId = appointmentId;
      this.setStatus('Requesting secure access...');
      let tokenRes;
      try {
        tokenRes = await API.post(`/api/consultations/${encodeURIComponent(appointmentId)}/livekit-token`);
      } catch (error) {
        console.error('LiveKit token request failed', error);
        tokenRes = { success: false, message: 'Unable to reach the consultation service.' };
      }
      if (!tokenRes.success) {
        const message = tokenRes.message || 'Unable to join consultation.';
        this.setStatus(message);
        showToast(message, 'error');
        return;
      }

      try {
        const LK = window.LivekitClient;
        this.room = new LK.Room({ adaptiveStream: true, dynacast: true });
        this.room.on(LK.RoomEvent.TrackSubscribed, (track) => {
          if (track.kind === LK.Track.Kind.Video) this.attachTrack(track, this.options.remoteVideoId || 'lk-remote-video');
          if (track.kind === LK.Track.Kind.Audio) this.attachTrack(track, this.options.remoteAudioId || 'lk-remote-audio');
        });
        this.room.on(LK.RoomEvent.TrackUnsubscribed, (track) => track.detach());
        this.room.on(LK.RoomEvent.Disconnected, () => {
          this.joined = false;
          this.setStatus('Disconnected');
        });
        await this.room.connect(tokenRes.server_url, tokenRes.token);
        await this.room.localParticipant.setMicrophoneEnabled(true);
        if (mode === 'video') {
          await this.room.localParticipant.setCameraEnabled(true);
          this.cameraEnabled = true;
        } else {
          await this.room.localParticipant.setCameraEnabled(false);
          this.cameraEnabled = false;
        }
        this.attachLocalTracks(LK);
        this.joined = true;
        this.setStatus('Connected');
        this.setupSocket();
        if (this.socket) this.socket.emit('join_consultation', { appointment_id: appointmentId });
      } catch (error) {
        console.error('LiveKit connection failed', error);
        this.setStatus('Connection failed');
        showToast('Unable to connect to the consultation. Check media permissions and network.', 'error');
      }
    }

    attachLocalTracks(LK) {
      const publications = this.room.localParticipant.trackPublications;
      if (publications) {
        publications.forEach(publication => {
          if (publication.track && publication.source === LK.Track.Source.Camera) {
            this.attachTrack(publication.track, this.options.localVideoId || 'lk-local-video');
          }
        });
      }
    }

    async toggleMicrophone() {
      if (!this.room) return;
      this.muted = !this.muted;
      await this.room.localParticipant.setMicrophoneEnabled(!this.muted);
    }

    async toggleCamera() {
      if (!this.room) return;
      this.cameraEnabled = !this.cameraEnabled;
      await this.room.localParticipant.setCameraEnabled(this.cameraEnabled);
    }

    async end() {
      if (this.room) {
        await this.room.disconnect();
        this.room = null;
      }
      if (this.socket) {
        this.socket.disconnect();
        this.socket = null;
      }
      this.joined = false;
      this.setStatus('Call ended');
    }

    sendMessage() {
      const input = document.getElementById(this.options.chatInputId || 'lk-chat-input');
      if (!input) return;
      const message = input.value.trim();
      if (!message || !this.appointmentId) return;
      if (!this.socket || !this.socket.connected) {
        showToast('Chat is not connected yet.', 'warning');
        return;
      }
      this.socket.emit('send_message', { appointment_id: this.appointmentId, message });
      input.value = '';
    }
  }

  window.ConsultCareCall = ConsultCareCall;
})();
